"""
Action Library - Pre-built actions for workflow automation

Provides a registry of actions that can be used in workflows and triggers.
"""

import asyncio
import subprocess
import sys
import json
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Callable, Awaitable, Union
from datetime import datetime
from pathlib import Path
from enum import Enum

logger = logging.getLogger(__name__)


@dataclass
class ActionResult:
    """Result of an action execution"""
    success: bool
    output: Any = None
    error: Optional[str] = None
    duration_ms: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


class ActionCategory(Enum):
    """Categories for organizing actions"""
    NOTIFICATION = "notification"
    QUEUE = "queue"
    CARD = "card"
    EXPORT = "export"
    SYSTEM = "system"
    CUSTOM = "custom"


@dataclass
class Action:
    """Action definition"""
    name: str
    description: str
    category: ActionCategory
    handler: Callable[..., Awaitable[ActionResult]]
    params_schema: Dict[str, Any] = field(default_factory=dict)
    requires_context: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'description': self.description,
            'category': self.category.value,
            'params': self.params_schema
        }


class ActionLibrary:
    """
    Library of pre-built actions for automation
    
    Actions can be executed by workflows and triggers.
    """
    
    def __init__(self):
        """Initialize the action library with built-in actions"""
        self._actions: Dict[str, Action] = {}
        self._notification_handlers: Dict[str, Callable] = {}
        self._queue_manager = None
        self._blacklist_manager = None
        self._export_manager = None
        
        # Register built-in actions
        self._register_builtin_actions()
        
        logger.info("ActionLibrary initialized with built-in actions")
    
    def _register_builtin_actions(self) -> None:
        """Register all built-in actions"""
        
        # Notification actions
        self.register_action(Action(
            name="send_notification",
            description="Send a notification through a channel (console, webhook, telegram, etc.)",
            category=ActionCategory.NOTIFICATION,
            handler=self._action_send_notification,
            params_schema={
                'channel': {'type': 'string', 'required': True, 'description': 'Notification channel'},
                'message': {'type': 'string', 'required': True, 'description': 'Message to send'},
                'title': {'type': 'string', 'required': False, 'description': 'Optional title'},
                'priority': {'type': 'string', 'required': False, 'default': 'normal'}
            }
        ))
        
        # Queue actions
        self.register_action(Action(
            name="add_to_queue",
            description="Add a card to a processing queue",
            category=ActionCategory.QUEUE,
            handler=self._action_add_to_queue,
            params_schema={
                'card': {'type': 'string', 'required': True, 'description': 'Card data'},
                'site': {'type': 'string', 'required': True, 'description': 'Target site'},
                'priority': {'type': 'integer', 'required': False, 'default': 0}
            }
        ))
        
        self.register_action(Action(
            name="remove_from_queue",
            description="Remove a card from a processing queue",
            category=ActionCategory.QUEUE,
            handler=self._action_remove_from_queue,
            params_schema={
                'card': {'type': 'string', 'required': True},
                'site': {'type': 'string', 'required': False}
            }
        ))
        
        # Card actions
        self.register_action(Action(
            name="blacklist_card",
            description="Add a card to the blacklist",
            category=ActionCategory.CARD,
            handler=self._action_blacklist_card,
            params_schema={
                'card': {'type': 'string', 'required': True, 'description': 'Card to blacklist'},
                'reason': {'type': 'string', 'required': False, 'description': 'Blacklist reason'}
            }
        ))
        
        self.register_action(Action(
            name="retry_with_site",
            description="Retry a card check with a different site",
            category=ActionCategory.CARD,
            handler=self._action_retry_with_site,
            params_schema={
                'card': {'type': 'string', 'required': True},
                'site': {'type': 'string', 'required': True},
                'delay_ms': {'type': 'integer', 'required': False, 'default': 0}
            }
        ))
        
        self.register_action(Action(
            name="mark_card_status",
            description="Update the status of a card",
            category=ActionCategory.CARD,
            handler=self._action_mark_card_status,
            params_schema={
                'card': {'type': 'string', 'required': True},
                'status': {'type': 'string', 'required': True, 'enum': ['live', 'dead', 'pending', 'unknown']}
            }
        ))
        
        # Export actions
        self.register_action(Action(
            name="export_results",
            description="Export check results to a file",
            category=ActionCategory.EXPORT,
            handler=self._action_export_results,
            params_schema={
                'format': {'type': 'string', 'required': True, 'enum': ['json', 'csv', 'txt']},
                'filepath': {'type': 'string', 'required': False},
                'filter': {'type': 'string', 'required': False, 'enum': ['all', 'live', 'dead']}
            }
        ))
        
        self.register_action(Action(
            name="append_to_file",
            description="Append data to a file",
            category=ActionCategory.EXPORT,
            handler=self._action_append_to_file,
            params_schema={
                'filepath': {'type': 'string', 'required': True},
                'content': {'type': 'string', 'required': True}
            }
        ))
        
        # System actions
        self.register_action(Action(
            name="run_script",
            description="Execute an external script",
            category=ActionCategory.SYSTEM,
            handler=self._action_run_script,
            params_schema={
                'script_path': {'type': 'string', 'required': True},
                'args': {'type': 'array', 'required': False, 'default': []},
                'timeout_ms': {'type': 'integer', 'required': False, 'default': 30000}
            }
        ))
        
        self.register_action(Action(
            name="delay",
            description="Wait for a specified duration",
            category=ActionCategory.SYSTEM,
            handler=self._action_delay,
            params_schema={
                'duration_ms': {'type': 'integer', 'required': True}
            }
        ))
        
        self.register_action(Action(
            name="log",
            description="Log a message",
            category=ActionCategory.SYSTEM,
            handler=self._action_log,
            params_schema={
                'message': {'type': 'string', 'required': True},
                'level': {'type': 'string', 'required': False, 'default': 'info', 'enum': ['debug', 'info', 'warning', 'error']}
            }
        ))
        
        self.register_action(Action(
            name="set_variable",
            description="Set a context variable",
            category=ActionCategory.SYSTEM,
            handler=self._action_set_variable,
            params_schema={
                'name': {'type': 'string', 'required': True},
                'value': {'type': 'any', 'required': True}
            },
            requires_context=True
        ))
        
        self.register_action(Action(
            name="http_request",
            description="Make an HTTP request",
            category=ActionCategory.SYSTEM,
            handler=self._action_http_request,
            params_schema={
                'url': {'type': 'string', 'required': True},
                'method': {'type': 'string', 'required': False, 'default': 'GET'},
                'headers': {'type': 'object', 'required': False},
                'body': {'type': 'string', 'required': False}
            }
        ))
    
    def register_action(self, action: Action) -> None:
        """Register a new action"""
        self._actions[action.name] = action
        logger.debug(f"Registered action: {action.name}")
    
    def register_notification_handler(self, channel: str, handler: Callable) -> None:
        """Register a notification channel handler"""
        self._notification_handlers[channel] = handler
    
    def set_queue_manager(self, manager) -> None:
        """Set the queue manager for queue actions"""
        self._queue_manager = manager
    
    def set_blacklist_manager(self, manager) -> None:
        """Set the blacklist manager"""
        self._blacklist_manager = manager
    
    def set_export_manager(self, manager) -> None:
        """Set the export manager"""
        self._export_manager = manager
    
    async def execute(
        self,
        action_name: str,
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None
    ) -> ActionResult:
        """
        Execute an action by name
        
        Args:
            action_name: Name of the action to execute
            params: Parameters for the action
            context: Optional execution context
            
        Returns:
            ActionResult with success status and output
        """
        action = self._actions.get(action_name)
        if not action:
            return ActionResult(
                success=False,
                error=f"Action '{action_name}' not found"
            )
        
        start_time = datetime.now()
        
        try:
            # Validate required params
            for param_name, param_def in action.params_schema.items():
                if param_def.get('required', False) and param_name not in params:
                    return ActionResult(
                        success=False,
                        error=f"Missing required parameter: {param_name}"
                    )
            
            # Apply defaults
            for param_name, param_def in action.params_schema.items():
                if param_name not in params and 'default' in param_def:
                    params[param_name] = param_def['default']
            
            # Execute the action
            if action.requires_context:
                result = await action.handler(params, context or {})
            else:
                result = await action.handler(params)
            
            result.duration_ms = (datetime.now() - start_time).total_seconds() * 1000
            return result
            
        except Exception as e:
            logger.error(f"Action {action_name} failed: {e}")
            return ActionResult(
                success=False,
                error=str(e),
                duration_ms=(datetime.now() - start_time).total_seconds() * 1000
            )
    
    def get_action(self, name: str) -> Optional[Dict[str, Any]]:
        """Get action details"""
        action = self._actions.get(name)
        return action.to_dict() if action else None
    
    def list_actions(self, category: Optional[ActionCategory] = None) -> List[Dict[str, Any]]:
        """List all available actions"""
        actions = list(self._actions.values())
        
        if category:
            actions = [a for a in actions if a.category == category]
        
        return [a.to_dict() for a in actions]
    
    def get_categories(self) -> List[str]:
        """Get list of action categories"""
        return [c.value for c in ActionCategory]
    
    # ===================
    # Action Implementations
    # ===================
    
    async def _action_send_notification(self, params: Dict[str, Any]) -> ActionResult:
        """Send a notification"""
        channel = params['channel']
        message = params['message']
        title = params.get('title', '')
        priority = params.get('priority', 'normal')
        
        # Check for registered handler
        if channel in self._notification_handlers:
            try:
                handler = self._notification_handlers[channel]
                if asyncio.iscoroutinefunction(handler):
                    await handler(message, title=title, priority=priority)
                else:
                    handler(message, title=title, priority=priority)
                return ActionResult(success=True, output={'channel': channel, 'sent': True})
            except Exception as e:
                return ActionResult(success=False, error=str(e))
        
        # Default handlers
        if channel == 'console':
            prefix = f"[{title}] " if title else ""
            print(f"📢 {prefix}{message}")
            return ActionResult(success=True, output={'channel': 'console', 'sent': True})
        
        elif channel == 'log':
            logger.info(f"NOTIFICATION: {title} - {message}")
            return ActionResult(success=True, output={'channel': 'log', 'sent': True})
        
        else:
            # Store for later pickup
            logger.info(f"Notification ({channel}): {title} - {message}")
            return ActionResult(
                success=True,
                output={'channel': channel, 'queued': True, 'message': message}
            )
    
    async def _action_add_to_queue(self, params: Dict[str, Any]) -> ActionResult:
        """Add card to processing queue"""
        card = params['card']
        site = params['site']
        priority = params.get('priority', 0)
        
        if self._queue_manager:
            try:
                self._queue_manager.add(card, site, priority=priority)
                return ActionResult(success=True, output={'card': card, 'site': site, 'queued': True})
            except Exception as e:
                return ActionResult(success=False, error=str(e))
        
        # Simulate if no queue manager
        logger.info(f"Would add to queue: {card} -> {site} (priority: {priority})")
        return ActionResult(success=True, output={'card': card, 'site': site, 'simulated': True})
    
    async def _action_remove_from_queue(self, params: Dict[str, Any]) -> ActionResult:
        """Remove card from queue"""
        card = params['card']
        site = params.get('site')
        
        if self._queue_manager:
            try:
                self._queue_manager.remove(card, site)
                return ActionResult(success=True, output={'card': card, 'removed': True})
            except Exception as e:
                return ActionResult(success=False, error=str(e))
        
        logger.info(f"Would remove from queue: {card}")
        return ActionResult(success=True, output={'card': card, 'simulated': True})
    
    async def _action_blacklist_card(self, params: Dict[str, Any]) -> ActionResult:
        """Add card to blacklist"""
        card = params['card']
        reason = params.get('reason', 'Automation blacklist')
        
        if self._blacklist_manager:
            try:
                self._blacklist_manager.add(card, reason=reason)
                return ActionResult(success=True, output={'card': card, 'blacklisted': True})
            except Exception as e:
                return ActionResult(success=False, error=str(e))
        
        logger.info(f"Would blacklist card: {card} (reason: {reason})")
        return ActionResult(success=True, output={'card': card, 'reason': reason, 'simulated': True})
    
    async def _action_retry_with_site(self, params: Dict[str, Any]) -> ActionResult:
        """Retry card check with different site"""
        card = params['card']
        site = params['site']
        delay_ms = params.get('delay_ms', 0)
        
        if delay_ms > 0:
            await asyncio.sleep(delay_ms / 1000)
        
        if self._queue_manager:
            try:
                self._queue_manager.add(card, site, priority=10)  # High priority for retry
                return ActionResult(success=True, output={'card': card, 'site': site, 'retrying': True})
            except Exception as e:
                return ActionResult(success=False, error=str(e))
        
        logger.info(f"Would retry: {card} with site {site}")
        return ActionResult(success=True, output={'card': card, 'site': site, 'simulated': True})
    
    async def _action_mark_card_status(self, params: Dict[str, Any]) -> ActionResult:
        """Update card status"""
        card = params['card']
        status = params['status']
        
        logger.info(f"Card {card} marked as {status}")
        return ActionResult(success=True, output={'card': card, 'status': status})
    
    async def _action_export_results(self, params: Dict[str, Any]) -> ActionResult:
        """Export results to file"""
        format_type = params['format']
        filepath = params.get('filepath') or f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{format_type}"
        filter_type = params.get('filter', 'all')
        
        if self._export_manager:
            try:
                result = self._export_manager.export(format_type, filepath, filter_type)
                return ActionResult(success=True, output={'filepath': filepath, 'count': result.get('count', 0)})
            except Exception as e:
                return ActionResult(success=False, error=str(e))
        
        logger.info(f"Would export to {filepath} (format: {format_type}, filter: {filter_type})")
        return ActionResult(success=True, output={'filepath': filepath, 'simulated': True})
    
    async def _action_append_to_file(self, params: Dict[str, Any]) -> ActionResult:
        """Append content to file"""
        filepath = params['filepath']
        content = params['content']
        
        try:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(path, 'a', encoding='utf-8') as f:
                f.write(content + '\n')
            
            return ActionResult(success=True, output={'filepath': filepath, 'appended': True})
        except Exception as e:
            return ActionResult(success=False, error=str(e))
    
    async def _action_run_script(self, params: Dict[str, Any]) -> ActionResult:
        """Execute external script"""
        script_path = params['script_path']
        args = params.get('args', [])
        timeout_ms = params.get('timeout_ms', 30000)
        
        if not Path(script_path).exists():
            return ActionResult(success=False, error=f"Script not found: {script_path}")

        try:
            # On Windows, Python scripts need explicit interpreter
            cmd = [script_path] + list(args)
            if sys.platform == 'win32' and script_path.endswith('.py'):
                cmd = [sys.executable, script_path] + list(args)

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout_ms / 1000
            )
            
            return ActionResult(
                success=process.returncode == 0,
                output={
                    'stdout': stdout.decode() if stdout else '',
                    'stderr': stderr.decode() if stderr else '',
                    'returncode': process.returncode
                },
                error=stderr.decode() if process.returncode != 0 and stderr else None
            )
        except asyncio.TimeoutError:
            return ActionResult(success=False, error=f"Script timed out after {timeout_ms}ms")
        except Exception as e:
            return ActionResult(success=False, error=str(e))
    
    async def _action_delay(self, params: Dict[str, Any]) -> ActionResult:
        """Wait for specified duration"""
        duration_ms = params['duration_ms']
        await asyncio.sleep(duration_ms / 1000)
        return ActionResult(success=True, output={'waited_ms': duration_ms})
    
    async def _action_log(self, params: Dict[str, Any]) -> ActionResult:
        """Log a message"""
        message = params['message']
        level = params.get('level', 'info')
        
        log_func = getattr(logger, level, logger.info)
        log_func(message)
        
        return ActionResult(success=True, output={'logged': True, 'level': level})
    
    async def _action_set_variable(self, params: Dict[str, Any], context: Dict[str, Any]) -> ActionResult:
        """Set a context variable"""
        name = params['name']
        value = params['value']
        
        context[name] = value
        return ActionResult(success=True, output={'variable': name, 'value': value})
    
    async def _action_http_request(self, params: Dict[str, Any]) -> ActionResult:
        """Make HTTP request"""
        import aiohttp
        
        url = params['url']
        method = params.get('method', 'GET')
        headers = params.get('headers', {})
        body = params.get('body')
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method,
                    url,
                    headers=headers,
                    data=body,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    text = await response.text()
                    return ActionResult(
                        success=response.status < 400,
                        output={
                            'status': response.status,
                            'body': text,
                            'headers': dict(response.headers)
                        }
                    )
        except ImportError:
            logger.warning(f"Import failed: {e}")
            # Fallback without aiohttp
            import urllib.request
            req = urllib.request.Request(url, method=method, headers=headers)
            if body:
                req.data = body.encode()
            
            try:
                with urllib.request.urlopen(req, timeout=30) as response:
                    return ActionResult(
                        success=response.status < 400,
                        output={
                            'status': response.status,
                            'body': response.read().decode()
                        }
                    )
            except Exception as e:
                return ActionResult(success=False, error=str(e))
