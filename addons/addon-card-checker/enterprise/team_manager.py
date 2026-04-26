
logger = logging.getLogger("addon-card-checker.team_manager")
"""
Team Manager - Enterprise team management with JSON storage.
"""

import json
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any
from enum import Enum
import logging


class TeamRole(str, Enum):
    """Roles within a team."""
    OWNER = 'owner'
    ADMIN = 'admin'
    MEMBER = 'member'


class TeamManager:
    """Manages enterprise teams and team membership."""
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent / 'data' / 'teams.json'
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._teams: Dict[str, Dict] = {}
        self._load()
    
    def _load(self) -> None:
        """Load teams from JSON storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self._teams = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._teams = {}
    
    def _save(self) -> None:
        """Persist teams to JSON storage."""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(self._teams, f, indent=2, default=str)
    
    def create_team(self, name: str, owner_id: str, description: str = '') -> Dict[str, Any]:
        """
        Create a new team.
        
        Args:
            name: Team name
            owner_id: User ID of the team owner
            description: Optional team description
            
        Returns:
            Created team dict
            
        Raises:
            ValueError: If team name already exists
        """
        # Check for duplicate names
        for team in self._teams.values():
            if team['name'].lower() == name.lower():
                raise ValueError(f"Team '{name}' already exists")
        
        team_id = str(uuid.uuid4())
        team = {
            'id': team_id,
            'name': name,
            'description': description,
            'owner_id': owner_id,
            'members': [
                {
                    'user_id': owner_id,
                    'role': TeamRole.OWNER.value,
                    'joined_at': datetime.utcnow().isoformat(),
                }
            ],
            'workspaces': [],
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat(),
            'is_active': True,
            'settings': {
                'allow_member_invite': False,
                'default_member_role': TeamRole.MEMBER.value,
            }
        }
        
        self._teams[team_id] = team
        self._save()
        
        return team
    
    def get_team(self, team_id: str) -> Optional[Dict[str, Any]]:
        """Get team by ID."""
        return self._teams.get(team_id)
    
    def get_team_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Get team by name (case-insensitive)."""
        for team in self._teams.values():
            if team['name'].lower() == name.lower():
                return team
        return None
    
    def update_team(self, team_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update team data.
        
        Args:
            team_id: Team ID to update
            data: Dictionary of fields to update
            
        Returns:
            Updated team dict or None if not found
        """
        if team_id not in self._teams:
            return None
        
        team = self._teams[team_id]
        allowed_fields = {'name', 'description', 'is_active', 'settings'}
        
        for field, value in data.items():
            if field in allowed_fields:
                if field == 'name':
                    # Check uniqueness
                    for t in self._teams.values():
                        if t['id'] != team_id and t['name'].lower() == value.lower():
                            raise ValueError(f"Team '{value}' already exists")
                team[field] = value
        
        team['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return team
    
    def delete_team(self, team_id: str) -> bool:
        """Delete a team."""
        if team_id in self._teams:
            del self._teams[team_id]
            self._save()
            return True
        return False
    
    def add_member(
        self, 
        team_id: str, 
        user_id: str, 
        role: str = 'member'
    ) -> Optional[Dict[str, Any]]:
        """
        Add a member to a team.
        
        Args:
            team_id: Team ID
            user_id: User ID to add
            role: Member role (admin, member)
            
        Returns:
            Updated team dict or None if team not found
            
        Raises:
            ValueError: If user is already a member
        """
        if team_id not in self._teams:
            return None
        
        team = self._teams[team_id]
        
        # Check if already a member
        for member in team['members']:
            if member['user_id'] == user_id:
                raise ValueError(f"User is already a member of this team")
        
        # Validate role
        valid_roles = [r.value for r in TeamRole if r != TeamRole.OWNER]
        if role not in valid_roles:
            raise ValueError(f"Invalid role. Must be one of: {valid_roles}")
        
        team['members'].append({
            'user_id': user_id,
            'role': role,
            'joined_at': datetime.utcnow().isoformat(),
        })
        
        team['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return team
    
    def remove_member(self, team_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Remove a member from a team.
        
        Args:
            team_id: Team ID
            user_id: User ID to remove
            
        Returns:
            Updated team dict or None if team not found
            
        Raises:
            ValueError: If trying to remove the owner
        """
        if team_id not in self._teams:
            return None
        
        team = self._teams[team_id]
        
        # Can't remove owner
        if team['owner_id'] == user_id:
            raise ValueError("Cannot remove team owner. Transfer ownership first.")
        
        # Find and remove member
        original_count = len(team['members'])
        team['members'] = [m for m in team['members'] if m['user_id'] != user_id]
        
        if len(team['members']) == original_count:
            raise ValueError("User is not a member of this team")
        
        team['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return team
    
    def get_team_members(self, team_id: str) -> List[Dict[str, Any]]:
        """
        Get all members of a team.
        
        Args:
            team_id: Team ID
            
        Returns:
            List of member dicts with user_id, role, joined_at
        """
        team = self._teams.get(team_id)
        if not team:
            return []
        
        return team['members']
    
    def get_member_role(self, team_id: str, user_id: str) -> Optional[str]:
        """Get a member's role in a team."""
        team = self._teams.get(team_id)
        if not team:
            return None
        
        for member in team['members']:
            if member['user_id'] == user_id:
                return member['role']
        return None
    
    def update_member_role(
        self, 
        team_id: str, 
        user_id: str, 
        new_role: str
    ) -> Optional[Dict[str, Any]]:
        """
        Update a member's role in a team.
        
        Args:
            team_id: Team ID
            user_id: User ID to update
            new_role: New role (admin, member)
            
        Returns:
            Updated team dict
            
        Raises:
            ValueError: If invalid role or trying to change owner's role
        """
        if team_id not in self._teams:
            return None
        
        team = self._teams[team_id]
        
        # Can't change owner's role
        if team['owner_id'] == user_id:
            raise ValueError("Cannot change owner's role. Transfer ownership first.")
        
        valid_roles = [r.value for r in TeamRole if r != TeamRole.OWNER]
        if new_role not in valid_roles:
            raise ValueError(f"Invalid role. Must be one of: {valid_roles}")
        
        for member in team['members']:
            if member['user_id'] == user_id:
                member['role'] = new_role
                team['updated_at'] = datetime.utcnow().isoformat()
                self._save()
                return team
        
        raise ValueError("User is not a member of this team")
    
    def transfer_ownership(
        self, 
        team_id: str, 
        new_owner_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Transfer team ownership to another member.
        
        Args:
            team_id: Team ID
            new_owner_id: User ID of the new owner
            
        Returns:
            Updated team dict
        """
        if team_id not in self._teams:
            return None
        
        team = self._teams[team_id]
        old_owner_id = team['owner_id']
        
        # Verify new owner is a member
        new_owner_member = None
        for member in team['members']:
            if member['user_id'] == new_owner_id:
                new_owner_member = member
                break
        
        if not new_owner_member:
            raise ValueError("New owner must be a team member")
        
        # Update roles
        for member in team['members']:
            if member['user_id'] == old_owner_id:
                member['role'] = TeamRole.ADMIN.value
            elif member['user_id'] == new_owner_id:
                member['role'] = TeamRole.OWNER.value
        
        team['owner_id'] = new_owner_id
        team['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return team
    
    def get_user_teams(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all teams a user belongs to."""
        teams = []
        for team in self._teams.values():
            for member in team['members']:
                if member['user_id'] == user_id:
                    teams.append({
                        'team': team,
                        'role': member['role'],
                    })
                    break
        return teams
    
    def is_member(self, team_id: str, user_id: str) -> bool:
        """Check if a user is a member of a team."""
        team = self._teams.get(team_id)
        if not team:
            return False
        
        return any(m['user_id'] == user_id for m in team['members'])
    
    def is_admin(self, team_id: str, user_id: str) -> bool:
        """Check if a user is an admin or owner of a team."""
        role = self.get_member_role(team_id, user_id)
        return role in (TeamRole.OWNER.value, TeamRole.ADMIN.value)
    
    def list_teams(self, include_inactive: bool = False) -> List[Dict[str, Any]]:
        """List all teams."""
        teams = []
        for team in self._teams.values():
            if include_inactive or team['is_active']:
                teams.append(team)
        return sorted(teams, key=lambda x: x['created_at'])
    
    def add_workspace(self, team_id: str, workspace_id: str) -> bool:
        """Add a workspace to a team."""
        if team_id not in self._teams:
            return False
        
        if workspace_id not in self._teams[team_id]['workspaces']:
            self._teams[team_id]['workspaces'].append(workspace_id)
            self._save()
        return True
    
    def remove_workspace(self, team_id: str, workspace_id: str) -> bool:
        """Remove a workspace from a team."""
        if team_id not in self._teams:
            return False
        
        if workspace_id in self._teams[team_id]['workspaces']:
            self._teams[team_id]['workspaces'].remove(workspace_id)
            self._save()
        return True
