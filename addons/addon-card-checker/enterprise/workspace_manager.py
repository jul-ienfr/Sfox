
logger = logging.getLogger("addon-card-checker.workspace_manager")
"""
Workspace Manager - Enterprise workspace management with JSON storage.
"""

import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any
import logging


class WorkspaceManager:
    """Manages workspaces for team collaboration."""
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent / 'data' / 'workspaces.json'
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._workspaces: Dict[str, Dict] = {}
        self._load()
    
    def _load(self) -> None:
        """Load workspaces from JSON storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self._workspaces = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._workspaces = {}
    
    def _save(self) -> None:
        """Persist workspaces to JSON storage."""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(self._workspaces, f, indent=2, default=str)
    
    def create_workspace(
        self, 
        name: str, 
        team_id: str,
        description: str = '',
        settings: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create a new workspace.
        
        Args:
            name: Workspace name
            team_id: ID of the team that owns this workspace
            description: Optional description
            settings: Optional workspace settings
            
        Returns:
            Created workspace dict
            
        Raises:
            ValueError: If workspace name already exists for this team
        """
        # Check for duplicate names in the same team
        for ws in self._workspaces.values():
            if ws['team_id'] == team_id and ws['name'].lower() == name.lower():
                raise ValueError(f"Workspace '{name}' already exists in this team")
        
        workspace_id = str(uuid.uuid4())
        workspace = {
            'id': workspace_id,
            'name': name,
            'description': description,
            'team_id': team_id,
            'shared_configs': [],
            'members': [],  # Optional: restrict to specific team members
            'settings': settings or {
                'is_public': False,  # Visible to all team members
                'allow_external_sharing': False,
                'default_config_visibility': 'team',  # team, workspace, private
            },
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat(),
            'is_active': True,
        }
        
        self._workspaces[workspace_id] = workspace
        self._save()
        
        return workspace
    
    def get_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        """Get workspace by ID."""
        return self._workspaces.get(workspace_id)
    
    def get_workspace_by_name(self, name: str, team_id: str) -> Optional[Dict[str, Any]]:
        """Get workspace by name within a team."""
        for ws in self._workspaces.values():
            if ws['team_id'] == team_id and ws['name'].lower() == name.lower():
                return ws
        return None
    
    def update_workspace(
        self, 
        workspace_id: str, 
        data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update workspace data.
        
        Args:
            workspace_id: Workspace ID
            data: Data to update
            
        Returns:
            Updated workspace or None if not found
        """
        if workspace_id not in self._workspaces:
            return None
        
        ws = self._workspaces[workspace_id]
        allowed_fields = {'name', 'description', 'settings', 'is_active'}
        
        for field, value in data.items():
            if field in allowed_fields:
                if field == 'name':
                    # Check uniqueness within team
                    for w in self._workspaces.values():
                        if (w['id'] != workspace_id and 
                            w['team_id'] == ws['team_id'] and 
                            w['name'].lower() == value.lower()):
                            raise ValueError(f"Workspace '{value}' already exists in this team")
                ws[field] = value
        
        ws['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return ws
    
    def delete_workspace(self, workspace_id: str) -> bool:
        """Delete a workspace."""
        if workspace_id in self._workspaces:
            del self._workspaces[workspace_id]
            self._save()
            return True
        return False
    
    def share_config(
        self, 
        workspace_id: str, 
        config_id: str,
        shared_by: str,
        visibility: str = 'workspace',
        metadata: Optional[Dict] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Share a config to a workspace.
        
        Args:
            workspace_id: Workspace ID
            config_id: Config ID to share
            shared_by: User ID who shared the config
            visibility: 'workspace', 'team', or 'public'
            metadata: Optional metadata about the shared config
            
        Returns:
            Updated workspace or None if not found
            
        Raises:
            ValueError: If config already shared
        """
        if workspace_id not in self._workspaces:
            return None
        
        ws = self._workspaces[workspace_id]
        
        # Check if already shared
        for config in ws['shared_configs']:
            if config['config_id'] == config_id:
                raise ValueError("Config is already shared in this workspace")
        
        shared_config = {
            'config_id': config_id,
            'shared_by': shared_by,
            'visibility': visibility,
            'metadata': metadata or {},
            'shared_at': datetime.utcnow().isoformat(),
            'last_updated': datetime.utcnow().isoformat(),
            'access_count': 0,
        }
        
        ws['shared_configs'].append(shared_config)
        ws['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return ws
    
    def unshare_config(self, workspace_id: str, config_id: str) -> Optional[Dict[str, Any]]:
        """
        Remove a config from a workspace.
        
        Args:
            workspace_id: Workspace ID
            config_id: Config ID to unshare
            
        Returns:
            Updated workspace or None if not found
        """
        if workspace_id not in self._workspaces:
            return None
        
        ws = self._workspaces[workspace_id]
        original_count = len(ws['shared_configs'])
        ws['shared_configs'] = [c for c in ws['shared_configs'] if c['config_id'] != config_id]
        
        if len(ws['shared_configs']) < original_count:
            ws['updated_at'] = datetime.utcnow().isoformat()
            self._save()
        
        return ws
    
    def get_shared_configs(
        self, 
        workspace_id: str,
        visibility: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all shared configs in a workspace.
        
        Args:
            workspace_id: Workspace ID
            visibility: Optional filter by visibility level
            
        Returns:
            List of shared config entries
        """
        ws = self._workspaces.get(workspace_id)
        if not ws:
            return []
        
        configs = ws['shared_configs']
        
        if visibility:
            configs = [c for c in configs if c['visibility'] == visibility]
        
        return configs
    
    def update_shared_config(
        self, 
        workspace_id: str, 
        config_id: str, 
        data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Update a shared config's metadata.
        
        Args:
            workspace_id: Workspace ID
            config_id: Config ID
            data: Data to update (visibility, metadata)
            
        Returns:
            Updated shared config entry or None
        """
        if workspace_id not in self._workspaces:
            return None
        
        ws = self._workspaces[workspace_id]
        
        for config in ws['shared_configs']:
            if config['config_id'] == config_id:
                if 'visibility' in data:
                    config['visibility'] = data['visibility']
                if 'metadata' in data:
                    config['metadata'].update(data['metadata'])
                config['last_updated'] = datetime.utcnow().isoformat()
                self._save()
                return config
        
        return None
    
    def record_config_access(self, workspace_id: str, config_id: str) -> None:
        """Record an access to a shared config (for analytics)."""
        if workspace_id not in self._workspaces:
            return
        
        ws = self._workspaces[workspace_id]
        for config in ws['shared_configs']:
            if config['config_id'] == config_id:
                config['access_count'] = config.get('access_count', 0) + 1
                config['last_accessed'] = datetime.utcnow().isoformat()
                self._save()
                return
    
    def add_member(self, workspace_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Add a member to a workspace (for restricted workspaces)."""
        if workspace_id not in self._workspaces:
            return None
        
        ws = self._workspaces[workspace_id]
        
        if user_id not in ws['members']:
            ws['members'].append(user_id)
            ws['updated_at'] = datetime.utcnow().isoformat()
            self._save()
        
        return ws
    
    def remove_member(self, workspace_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Remove a member from a workspace."""
        if workspace_id not in self._workspaces:
            return None
        
        ws = self._workspaces[workspace_id]
        
        if user_id in ws['members']:
            ws['members'].remove(user_id)
            ws['updated_at'] = datetime.utcnow().isoformat()
            self._save()
        
        return ws
    
    def can_access(self, workspace_id: str, user_id: str, team_members: List[str]) -> bool:
        """
        Check if a user can access a workspace.
        
        Args:
            workspace_id: Workspace ID
            user_id: User ID to check
            team_members: List of user IDs who are members of the workspace's team
            
        Returns:
            True if user can access
        """
        ws = self._workspaces.get(workspace_id)
        if not ws or not ws['is_active']:
            return False
        
        # Public workspaces accessible to all team members
        if ws['settings'].get('is_public', False):
            return user_id in team_members
        
        # Non-public workspaces: must be explicitly a member
        if ws['members']:
            return user_id in ws['members']
        
        # No explicit members = accessible to all team members
        return user_id in team_members
    
    def get_team_workspaces(
        self, 
        team_id: str, 
        include_inactive: bool = False
    ) -> List[Dict[str, Any]]:
        """Get all workspaces for a team."""
        workspaces = []
        for ws in self._workspaces.values():
            if ws['team_id'] == team_id:
                if include_inactive or ws['is_active']:
                    workspaces.append(ws)
        return sorted(workspaces, key=lambda x: x['created_at'])
    
    def get_user_workspaces(
        self, 
        user_id: str, 
        team_ids: List[str]
    ) -> List[Dict[str, Any]]:
        """Get all workspaces a user can access."""
        workspaces = []
        for ws in self._workspaces.values():
            if not ws['is_active']:
                continue
            
            if ws['team_id'] not in team_ids:
                continue
            
            # User can access if public or explicitly a member
            if ws['settings'].get('is_public', False) or user_id in ws['members'] or not ws['members']:
                workspaces.append(ws)
        
        return sorted(workspaces, key=lambda x: x['created_at'])
    
    def list_workspaces(self, include_inactive: bool = False) -> List[Dict[str, Any]]:
        """List all workspaces."""
        workspaces = []
        for ws in self._workspaces.values():
            if include_inactive or ws['is_active']:
                workspaces.append(ws)
        return sorted(workspaces, key=lambda x: x['created_at'])
