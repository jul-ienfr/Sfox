"""
Enterprise Module - Card Checker Addon
Multi-user, team management, SSO, and audit logging for enterprise deployments.
"""

from .user_manager import UserManager
from .team_manager import TeamManager
from .role_manager import RoleManager, Permission, Role
from .workspace_manager import WorkspaceManager
from .sso_handler import SSOHandler, SSOProvider
from .audit_log import AuditLogger

__all__ = [
    'UserManager',
    'TeamManager',
    'RoleManager',
    'Permission',
    'Role',
    'WorkspaceManager',
    'SSOHandler',
    'SSOProvider',
    'AuditLogger',
]

__version__ = '1.0.0'
