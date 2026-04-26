"""
Audit Logger - Enterprise audit logging with JSON storage.
"""

import json
import csv
import io
import uuid
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any, Union
from enum import Enum
import logging

logger = logging.getLogger("addon-card-checker.audit_log")


class AuditAction(str, Enum):
    """Predefined audit actions."""
    # User actions
    USER_LOGIN = 'user.login'
    USER_LOGOUT = 'user.logout'
    USER_CREATED = 'user.created'
    USER_UPDATED = 'user.updated'
    USER_DELETED = 'user.deleted'
    USER_PASSWORD_CHANGED = 'user.password_changed'
    USER_SSO_LINKED = 'user.sso_linked'
    
    # Team actions
    TEAM_CREATED = 'team.created'
    TEAM_UPDATED = 'team.updated'
    TEAM_DELETED = 'team.deleted'
    TEAM_MEMBER_ADDED = 'team.member_added'
    TEAM_MEMBER_REMOVED = 'team.member_removed'
    TEAM_OWNERSHIP_TRANSFERRED = 'team.ownership_transferred'
    
    # Workspace actions
    WORKSPACE_CREATED = 'workspace.created'
    WORKSPACE_UPDATED = 'workspace.updated'
    WORKSPACE_DELETED = 'workspace.deleted'
    
    # Config actions
    CONFIG_CREATED = 'config.created'
    CONFIG_UPDATED = 'config.updated'
    CONFIG_DELETED = 'config.deleted'
    CONFIG_SHARED = 'config.shared'
    CONFIG_UNSHARED = 'config.unshared'
    CONFIG_EXPORTED = 'config.exported'
    CONFIG_IMPORTED = 'config.imported'
    
    # Security actions
    PERMISSION_GRANTED = 'security.permission_granted'
    PERMISSION_DENIED = 'security.permission_denied'
    ROLE_CREATED = 'security.role_created'
    ROLE_UPDATED = 'security.role_updated'
    ROLE_DELETED = 'security.role_deleted'
    ACCESS_DENIED = 'security.access_denied'
    
    # SSO actions
    SSO_PROVIDER_CONFIGURED = 'sso.provider_configured'
    SSO_PROVIDER_DISABLED = 'sso.provider_disabled'
    SSO_LOGIN_SUCCESS = 'sso.login_success'
    SSO_LOGIN_FAILED = 'sso.login_failed'
    
    # System actions
    SYSTEM_SETTINGS_CHANGED = 'system.settings_changed'
    AUDIT_LOG_EXPORTED = 'system.audit_exported'


class AuditSeverity(str, Enum):
    """Audit event severity levels."""
    INFO = 'info'
    WARNING = 'warning'
    ERROR = 'error'
    CRITICAL = 'critical'


class AuditLogger:
    """Enterprise audit logging system with JSON storage."""
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent / 'data' / 'audit_logs.json'
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._logs: List[Dict] = []
        self._metadata: Dict[str, Any] = {}
        self._load()
    
    def _load(self) -> None:
        """Load audit logs from JSON storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._logs = data.get('logs', [])
                    self._metadata = data.get('metadata', {})
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Failed to load audit logs: {e}", exc_info=True)
                self._logs = []
                self._metadata = {}
    
    def _save(self) -> None:
        """Persist audit logs to JSON storage."""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump({
                'logs': self._logs,
                'metadata': self._metadata,
            }, f, indent=2, default=str)
    
    def log_action(
        self,
        user_id: str,
        action: Union[str, AuditAction],
        details: Optional[Dict[str, Any]] = None,
        severity: Union[str, AuditSeverity] = AuditSeverity.INFO,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Log an audit action.
        
        Args:
            user_id: ID of user performing the action
            action: Action being performed
            details: Additional details about the action
            severity: Event severity level
            target_type: Type of resource being acted upon
            target_id: ID of resource being acted upon
            ip_address: Client IP address
            user_agent: Client user agent
            
        Returns:
            Created audit log entry
        """
        # Convert enums to strings
        if isinstance(action, AuditAction):
            action = action.value
        if isinstance(severity, AuditSeverity):
            severity = severity.value
        
        log_entry = {
            'id': str(uuid.uuid4()),
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': user_id,
            'action': action,
            'severity': severity,
            'details': details or {},
            'target': {
                'type': target_type,
                'id': target_id,
            } if target_type or target_id else None,
            'context': {
                'ip_address': ip_address,
                'user_agent': user_agent,
            },
        }
        
        self._logs.append(log_entry)
        self._save()
        
        return log_entry
    
    def get_logs(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 100,
        offset: int = 0,
        order: str = 'desc',
    ) -> Dict[str, Any]:
        """
        Get audit logs with optional filters.
        
        Args:
            filters: Filter criteria:
                - user_id: Filter by user
                - action: Filter by action (supports prefix matching with *)
                - severity: Filter by severity level
                - target_type: Filter by target type
                - target_id: Filter by target ID
                - from_date: Start date (ISO format)
                - to_date: End date (ISO format)
            limit: Maximum number of logs to return
            offset: Number of logs to skip
            order: Sort order ('asc' or 'desc')
            
        Returns:
            Dict with logs, total count, and pagination info
        """
        filters = filters or {}
        
        # Start with all logs
        filtered = self._logs.copy()
        
        # Apply filters
        if 'user_id' in filters:
            filtered = [l for l in filtered if l['user_id'] == filters['user_id']]
        
        if 'action' in filters:
            action_filter = filters['action']
            if action_filter.endswith('*'):
                prefix = action_filter[:-1]
                filtered = [l for l in filtered if l['action'].startswith(prefix)]
            else:
                filtered = [l for l in filtered if l['action'] == action_filter]
        
        if 'severity' in filters:
            if isinstance(filters['severity'], list):
                filtered = [l for l in filtered if l['severity'] in filters['severity']]
            else:
                filtered = [l for l in filtered if l['severity'] == filters['severity']]
        
        if 'target_type' in filters:
            filtered = [
                l for l in filtered 
                if l.get('target') and l['target'].get('type') == filters['target_type']
            ]
        
        if 'target_id' in filters:
            filtered = [
                l for l in filtered 
                if l.get('target') and l['target'].get('id') == filters['target_id']
            ]
        
        if 'from_date' in filters:
            from_date = datetime.fromisoformat(filters['from_date'].replace('Z', '+00:00'))
            filtered = [
                l for l in filtered 
                if datetime.fromisoformat(l['timestamp']) >= from_date
            ]
        
        if 'to_date' in filters:
            to_date = datetime.fromisoformat(filters['to_date'].replace('Z', '+00:00'))
            filtered = [
                l for l in filtered 
                if datetime.fromisoformat(l['timestamp']) <= to_date
            ]
        
        # Sort
        filtered.sort(
            key=lambda x: x['timestamp'],
            reverse=(order == 'desc')
        )
        
        total = len(filtered)
        
        # Paginate
        paginated = filtered[offset:offset + limit]
        
        return {
            'logs': paginated,
            'total': total,
            'limit': limit,
            'offset': offset,
            'has_more': offset + limit < total,
        }
    
    def get_log(self, log_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific audit log entry by ID."""
        for log in self._logs:
            if log['id'] == log_id:
                return log
        return None
    
    def get_user_activity(
        self,
        user_id: str,
        days: int = 30,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent activity for a specific user."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        result = self.get_logs(
            filters={
                'user_id': user_id,
                'from_date': cutoff.isoformat(),
            },
            limit=limit,
        )
        
        return result['logs']
    
    def get_security_events(
        self,
        days: int = 7,
        include_info: bool = False
    ) -> List[Dict[str, Any]]:
        """Get security-related audit events."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        severities = [AuditSeverity.WARNING.value, AuditSeverity.ERROR.value, AuditSeverity.CRITICAL.value]
        if include_info:
            severities.append(AuditSeverity.INFO.value)
        
        result = self.get_logs(
            filters={
                'action': 'security.*',
                'severity': severities,
                'from_date': cutoff.isoformat(),
            },
            limit=500,
        )
        
        return result['logs']
    
    def export_logs(
        self,
        format: str = 'json',
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 10000
    ) -> str:
        """
        Export audit logs in various formats.
        
        Args:
            format: Export format ('json', 'csv', 'jsonl')
            filters: Optional filters to apply
            limit: Maximum number of logs to export
            
        Returns:
            Exported data as string
        """
        result = self.get_logs(filters=filters, limit=limit)
        logs = result['logs']
        
        if format == 'json':
            return json.dumps(logs, indent=2, default=str)
        
        elif format == 'jsonl':
            lines = [json.dumps(log, default=str) for log in logs]
            return '\n'.join(lines)
        
        elif format == 'csv':
            if not logs:
                return ''
            
            output = io.StringIO()
            
            # Flatten the structure for CSV
            fieldnames = [
                'id', 'timestamp', 'user_id', 'action', 'severity',
                'target_type', 'target_id', 'ip_address', 'user_agent', 'details'
            ]
            
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()
            
            for log in logs:
                row = {
                    'id': log['id'],
                    'timestamp': log['timestamp'],
                    'user_id': log['user_id'],
                    'action': log['action'],
                    'severity': log['severity'],
                    'target_type': log.get('target', {}).get('type', ''),
                    'target_id': log.get('target', {}).get('id', ''),
                    'ip_address': log.get('context', {}).get('ip_address', ''),
                    'user_agent': log.get('context', {}).get('user_agent', ''),
                    'details': json.dumps(log.get('details', {})),
                }
                writer.writerow(row)
            
            return output.getvalue()
        
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def get_statistics(
        self,
        days: int = 30
    ) -> Dict[str, Any]:
        """Get audit log statistics."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        recent_logs = [
            l for l in self._logs
            if datetime.fromisoformat(l['timestamp']) >= cutoff
        ]
        
        # Count by action category
        action_counts: Dict[str, int] = {}
        for log in recent_logs:
            category = log['action'].split('.')[0]
            action_counts[category] = action_counts.get(category, 0) + 1
        
        # Count by severity
        severity_counts: Dict[str, int] = {}
        for log in recent_logs:
            severity = log['severity']
            severity_counts[severity] = severity_counts.get(severity, 0) + 1
        
        # Count by user
        user_counts: Dict[str, int] = {}
        for log in recent_logs:
            user_id = log['user_id']
            user_counts[user_id] = user_counts.get(user_id, 0) + 1
        
        # Top 10 most active users
        top_users = sorted(user_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        return {
            'period_days': days,
            'total_events': len(recent_logs),
            'by_category': action_counts,
            'by_severity': severity_counts,
            'top_users': [{'user_id': u[0], 'count': u[1]} for u in top_users],
            'events_per_day': len(recent_logs) / days if days > 0 else 0,
        }
    
    def purge_old_logs(self, retention_days: int = 90) -> int:
        """
        Purge logs older than retention period.
        
        Args:
            retention_days: Number of days to retain logs
            
        Returns:
            Number of logs purged
        """
        cutoff = datetime.utcnow() - timedelta(days=retention_days)
        original_count = len(self._logs)
        
        self._logs = [
            l for l in self._logs
            if datetime.fromisoformat(l['timestamp']) >= cutoff
        ]
        
        purged = original_count - len(self._logs)
        
        if purged > 0:
            self._metadata['last_purge'] = datetime.utcnow().isoformat()
            self._metadata['last_purge_count'] = purged
            self._save()
        
        return purged
    
    def get_metadata(self) -> Dict[str, Any]:
        """Get audit log metadata."""
        return {
            **self._metadata,
            'total_logs': len(self._logs),
            'oldest_log': self._logs[0]['timestamp'] if self._logs else None,
            'newest_log': self._logs[-1]['timestamp'] if self._logs else None,
        }
