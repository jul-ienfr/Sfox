
logger = logging.getLogger("addon-card-checker.role_manager")
"""
Role Manager - Enterprise role-based access control with JSON storage.
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Set, Any
from enum import Enum
import logging


class Permission(str, Enum):
    """Available permissions in the system."""
    # Basic permissions
    READ = 'read'
    WRITE = 'write'
    DELETE = 'delete'
    
    # Admin permissions
    ADMIN = 'admin'
    MANAGE_USERS = 'manage_users'
    MANAGE_TEAMS = 'manage_teams'
    MANAGE_ROLES = 'manage_roles'
    
    # Feature-specific permissions
    CREATE_CONFIG = 'create_config'
    EDIT_CONFIG = 'edit_config'
    DELETE_CONFIG = 'delete_config'
    SHARE_CONFIG = 'share_config'
    EXPORT_CONFIG = 'export_config'
    IMPORT_CONFIG = 'import_config'
    
    # Workspace permissions
    CREATE_WORKSPACE = 'create_workspace'
    MANAGE_WORKSPACE = 'manage_workspace'
    
    # Audit permissions
    VIEW_AUDIT_LOG = 'view_audit_log'
    EXPORT_AUDIT_LOG = 'export_audit_log'
    
    # Billing permissions
    VIEW_BILLING = 'view_billing'
    MANAGE_BILLING = 'manage_billing'


class Role(str, Enum):
    """Built-in roles."""
    ADMIN = 'admin'
    EDITOR = 'editor'
    VIEWER = 'viewer'


# Default permissions for each role
DEFAULT_ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    Role.ADMIN.value: {p.value for p in Permission},  # All permissions
    Role.EDITOR.value: {
        Permission.READ.value,
        Permission.WRITE.value,
        Permission.CREATE_CONFIG.value,
        Permission.EDIT_CONFIG.value,
        Permission.SHARE_CONFIG.value,
        Permission.EXPORT_CONFIG.value,
        Permission.IMPORT_CONFIG.value,
        Permission.CREATE_WORKSPACE.value,
        Permission.VIEW_AUDIT_LOG.value,
    },
    Role.VIEWER.value: {
        Permission.READ.value,
        Permission.EXPORT_CONFIG.value,
    },
}


class RoleManager:
    """Manages roles and permissions with JSON storage."""
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent / 'data' / 'roles.json'
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._roles: Dict[str, Dict] = {}
        self._user_permissions: Dict[str, Dict] = {}  # Custom per-user overrides
        self._load()
    
    def _load(self) -> None:
        """Load roles from JSON storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._roles = data.get('roles', {})
                    self._user_permissions = data.get('user_permissions', {})
            except (json.JSONDecodeError, IOError):
                logger.error(f"Error in exception handler: {e}", exc_info=True)
                self._roles = {}
                self._user_permissions = {}
        
        # Ensure default roles exist
        self._ensure_defaults()
    
    def _save(self) -> None:
        """Persist roles to JSON storage."""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump({
                'roles': self._roles,
                'user_permissions': self._user_permissions,
            }, f, indent=2, default=str)
    
    def _ensure_defaults(self) -> None:
        """Ensure default roles are created."""
        for role in Role:
            if role.value not in self._roles:
                self._roles[role.value] = {
                    'name': role.value,
                    'permissions': list(DEFAULT_ROLE_PERMISSIONS[role.value]),
                    'is_builtin': True,
                    'description': f"Default {role.value} role",
                    'created_at': datetime.utcnow().isoformat(),
                }
        self._save()
    
    def get_permissions(self, role: str) -> Set[str]:
        """
        Get all permissions for a role.
        
        Args:
            role: Role name
            
        Returns:
            Set of permission names
        """
        role_data = self._roles.get(role)
        if role_data:
            return set(role_data['permissions'])
        return set()
    
    def check_permission(
        self, 
        user_id: str, 
        permission: str,
        user_role: Optional[str] = None
    ) -> bool:
        """
        Check if a user has a specific permission.
        
        Args:
            user_id: User ID to check
            permission: Permission to check for
            user_role: User's role (optional, for efficiency if already known)
            
        Returns:
            True if user has permission
        """
        # Check for explicit deny
        user_overrides = self._user_permissions.get(user_id, {})
        if permission in user_overrides.get('denied', []):
            return False
        
        # Check for explicit grant
        if permission in user_overrides.get('granted', []):
            return True
        
        # Check role permissions
        if user_role:
            return permission in self.get_permissions(user_role)
        
        return False
    
    def check_permissions(
        self,
        user_id: str,
        permissions: List[str],
        user_role: Optional[str] = None,
        require_all: bool = True
    ) -> bool:
        """
        Check if a user has multiple permissions.
        
        Args:
            user_id: User ID to check
            permissions: List of permissions to check
            user_role: User's role
            require_all: If True, all permissions required; if False, any one is sufficient
            
        Returns:
            True if permission check passes
        """
        results = [self.check_permission(user_id, p, user_role) for p in permissions]
        return all(results) if require_all else any(results)
    
    def grant_permission(self, user_id: str, permission: str) -> None:
        """
        Grant an additional permission to a user.
        
        Args:
            user_id: User ID
            permission: Permission to grant
        """
        if user_id not in self._user_permissions:
            self._user_permissions[user_id] = {'granted': [], 'denied': []}
        
        if permission not in self._user_permissions[user_id]['granted']:
            self._user_permissions[user_id]['granted'].append(permission)
        
        # Remove from denied if present
        if permission in self._user_permissions[user_id]['denied']:
            self._user_permissions[user_id]['denied'].remove(permission)
        
        self._save()
    
    def deny_permission(self, user_id: str, permission: str) -> None:
        """
        Explicitly deny a permission to a user.
        
        Args:
            user_id: User ID
            permission: Permission to deny
        """
        if user_id not in self._user_permissions:
            self._user_permissions[user_id] = {'granted': [], 'denied': []}
        
        if permission not in self._user_permissions[user_id]['denied']:
            self._user_permissions[user_id]['denied'].append(permission)
        
        # Remove from granted if present
        if permission in self._user_permissions[user_id]['granted']:
            self._user_permissions[user_id]['granted'].remove(permission)
        
        self._save()
    
    def reset_user_permissions(self, user_id: str) -> None:
        """Reset all custom permissions for a user."""
        if user_id in self._user_permissions:
            del self._user_permissions[user_id]
            self._save()
    
    def get_user_permissions(
        self, 
        user_id: str, 
        user_role: str
    ) -> Dict[str, Any]:
        """
        Get complete permission set for a user.
        
        Args:
            user_id: User ID
            user_role: User's role
            
        Returns:
            Dict with role permissions and overrides
        """
        role_perms = self.get_permissions(user_role)
        overrides = self._user_permissions.get(user_id, {'granted': [], 'denied': []})
        
        # Calculate effective permissions
        effective = (role_perms | set(overrides['granted'])) - set(overrides['denied'])
        
        return {
            'role': user_role,
            'role_permissions': list(role_perms),
            'granted_overrides': overrides['granted'],
            'denied_overrides': overrides['denied'],
            'effective_permissions': list(effective),
        }
    
    def create_role(
        self, 
        name: str, 
        permissions: List[str], 
        description: str = ''
    ) -> Dict[str, Any]:
        """
        Create a custom role.
        
        Args:
            name: Role name
            permissions: List of permissions
            description: Role description
            
        Returns:
            Created role dict
            
        Raises:
            ValueError: If role already exists
        """
        if name in self._roles:
            raise ValueError(f"Role '{name}' already exists")
        
        # Validate permissions
        valid_permissions = {p.value for p in Permission}
        invalid = set(permissions) - valid_permissions
        if invalid:
            raise ValueError(f"Invalid permissions: {invalid}")
        
        role = {
            'name': name,
            'permissions': permissions,
            'is_builtin': False,
            'description': description,
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat(),
        }
        
        self._roles[name] = role
        self._save()
        
        return role
    
    def update_role(self, name: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update a role.
        
        Args:
            name: Role name
            data: Data to update
            
        Returns:
            Updated role or None if not found
            
        Raises:
            ValueError: If trying to modify builtin role
        """
        if name not in self._roles:
            return None
        
        role = self._roles[name]
        
        if role['is_builtin'] and 'permissions' in data:
            raise ValueError("Cannot modify permissions of builtin roles")
        
        if 'permissions' in data:
            valid_permissions = {p.value for p in Permission}
            invalid = set(data['permissions']) - valid_permissions
            if invalid:
                raise ValueError(f"Invalid permissions: {invalid}")
            role['permissions'] = data['permissions']
        
        if 'description' in data:
            role['description'] = data['description']
        
        role['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return role
    
    def delete_role(self, name: str) -> bool:
        """
        Delete a custom role.
        
        Args:
            name: Role name
            
        Returns:
            True if deleted
            
        Raises:
            ValueError: If trying to delete builtin role
        """
        if name not in self._roles:
            return False
        
        if self._roles[name]['is_builtin']:
            raise ValueError("Cannot delete builtin roles")
        
        del self._roles[name]
        self._save()
        return True
    
    def list_roles(self) -> List[Dict[str, Any]]:
        """List all roles."""
        return list(self._roles.values())
    
    def list_permissions(self) -> List[str]:
        """List all available permissions."""
        return [p.value for p in Permission]
    
    def role_exists(self, name: str) -> bool:
        """Check if a role exists."""
        return name in self._roles
