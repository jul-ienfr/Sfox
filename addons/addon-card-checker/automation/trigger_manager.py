"""
Trigger Manager - Event-driven automation triggers

Manages triggers that fire actions based on events and conditions.
"""

import asyncio
import uuid
import logging
import re
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Callable, Union
from datetime import datetime

logger = logging.getLogger(__name__)


class TriggerEvent(Enum):
    """Available trigger events"""
    ON_SUCCESS = "on_success"
    ON_FAILURE = "on_failure"
    ON_3DS = "on_3ds"
    ON_BALANCE_FOUND = "on_balance_found"
    ON_CARD_LIVE = "on_card_live"
    ON_CARD_DEAD = "on_card_dead"
    ON_SOFT_DECLINE = "on_soft_decline"
    ON_HARD_DECLINE = "on_hard_decline"
    ON_RATE_LIMIT = "on_rate_limit"
    ON_QUEUE_EMPTY = "on_queue_empty"
    ON_QUEUE_FULL = "on_queue_full"
    ON_ERROR = "on_error"
    ON_BATCH_COMPLETE = "on_batch_complete"
    ON_THRESHOLD_REACHED = "on_threshold_reached"
    ON_CUSTOM = "on_custom"


class ConditionOperator(Enum):
    """Operators for condition evaluation"""
    EQUALS = "eq"
    NOT_EQUALS = "neq"
    GREATER_THAN = "gt"
    GREATER_OR_EQUAL = "gte"
    LESS_THAN = "lt"
    LESS_OR_EQUAL = "lte"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    MATCHES = "matches"  # Regex
    IN = "in"
    NOT_IN = "not_in"
    EXISTS = "exists"
    NOT_EXISTS = "not_exists"


@dataclass
class TriggerCondition:
    """Single condition for trigger evaluation"""
    field: str  # Dot-notation path in event data
    operator: ConditionOperator
    value: Any = None
    
    def evaluate(self, data: Dict[str, Any]) -> bool:
        """Evaluate this condition against event data"""
        # Get field value using dot notation
        field_value = self._get_field_value(data, self.field)
        
        try:
            if self.operator == ConditionOperator.EQUALS:
                return field_value == self.value
            elif self.operator == ConditionOperator.NOT_EQUALS:
                return field_value != self.value
            elif self.operator == ConditionOperator.GREATER_THAN:
                return field_value > self.value
            elif self.operator == ConditionOperator.GREATER_OR_EQUAL:
                return field_value >= self.value
            elif self.operator == ConditionOperator.LESS_THAN:
                return field_value < self.value
            elif self.operator == ConditionOperator.LESS_OR_EQUAL:
                return field_value <= self.value
            elif self.operator == ConditionOperator.CONTAINS:
                return self.value in field_value
            elif self.operator == ConditionOperator.NOT_CONTAINS:
                return self.value not in field_value
            elif self.operator == ConditionOperator.MATCHES:
                return bool(re.match(self.value, str(field_value)))
            elif self.operator == ConditionOperator.IN:
                return field_value in self.value
            elif self.operator == ConditionOperator.NOT_IN:
                return field_value not in self.value
            elif self.operator == ConditionOperator.EXISTS:
                return field_value is not None
            elif self.operator == ConditionOperator.NOT_EXISTS:
                return field_value is None
        except (TypeError, AttributeError):
            return False
        
        return False
    
    def _get_field_value(self, data: Dict[str, Any], field_path: str) -> Any:
        """Get nested field value using dot notation"""
        parts = field_path.split('.')
        value = data
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            elif hasattr(value, part):
                value = getattr(value, part)
            else:
                return None
        return value
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'field': self.field,
            'operator': self.operator.value,
            'value': self.value
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TriggerCondition':
        return cls(
            field=data['field'],
            operator=ConditionOperator(data['operator']),
            value=data.get('value')
        )


@dataclass
class TriggerAction:
    """Action to execute when trigger fires"""
    action_name: str
    params: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'action_name': self.action_name,
            'params': self.params
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TriggerAction':
        return cls(
            action_name=data['action_name'],
            params=data.get('params', {})
        )


@dataclass
class Trigger:
    """Trigger definition"""
    id: str
    name: str
    event: TriggerEvent
    conditions: List[TriggerCondition]
    actions: List[TriggerAction]
    condition_mode: str = "all"  # "all" (AND) or "any" (OR)
    enabled: bool = True
    priority: int = 0  # Higher priority triggers fire first
    max_fires: Optional[int] = None  # None = unlimited
    cooldown_ms: int = 0  # Minimum time between fires
    
    # Runtime state
    fire_count: int = 0
    last_fired: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def can_fire(self) -> bool:
        """Check if trigger can fire based on limits and cooldown"""
        if not self.enabled:
            return False
        
        if self.max_fires is not None and self.fire_count >= self.max_fires:
            return False
        
        if self.cooldown_ms > 0 and self.last_fired:
            elapsed = (datetime.now() - self.last_fired).total_seconds() * 1000
            if elapsed < self.cooldown_ms:
                return False
        
        return True
    
    def evaluate_conditions(self, data: Dict[str, Any]) -> bool:
        """Evaluate all conditions against event data"""
        if not self.conditions:
            return True
        
        if self.condition_mode == "all":
            return all(c.evaluate(data) for c in self.conditions)
        else:  # "any"
            return any(c.evaluate(data) for c in self.conditions)
    
    def record_fire(self) -> None:
        """Record that the trigger has fired"""
        self.fire_count += 1
        self.last_fired = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'event': self.event.value,
            'conditions': [c.to_dict() for c in self.conditions],
            'actions': [a.to_dict() for a in self.actions],
            'condition_mode': self.condition_mode,
            'enabled': self.enabled,
            'priority': self.priority,
            'max_fires': self.max_fires,
            'cooldown_ms': self.cooldown_ms,
            'fire_count': self.fire_count,
            'last_fired': self.last_fired.isoformat() if self.last_fired else None,
            'created_at': self.created_at.isoformat()
        }


class TriggerManager:
    """
    Manages event-driven triggers
    
    Triggers listen for events and execute actions when conditions are met.
    """
    
    def __init__(self, action_library=None):
        """
        Initialize the trigger manager
        
        Args:
            action_library: ActionLibrary instance for executing actions
        """
        self._triggers: Dict[str, Trigger] = {}
        self._event_triggers: Dict[TriggerEvent, List[str]] = {e: [] for e in TriggerEvent}
        self._action_library = action_library
        self._hooks: Dict[str, List[Callable]] = {
            'on_trigger_fire': [],
            'on_trigger_action': [],
        }
        logger.info("TriggerManager initialized")
    
    def set_action_library(self, action_library) -> None:
        """Set the action library for executing actions"""
        self._action_library = action_library
    
    def register_hook(self, event: str, callback: Callable) -> None:
        """Register a hook callback"""
        if event in self._hooks:
            self._hooks[event].append(callback)
    
    def add_trigger(
        self,
        event: Union[TriggerEvent, str],
        conditions: List[Dict[str, Any]],
        actions: List[Dict[str, Any]],
        name: Optional[str] = None,
        condition_mode: str = "all",
        enabled: bool = True,
        priority: int = 0,
        max_fires: Optional[int] = None,
        cooldown_ms: int = 0
    ) -> str:
        """
        Add a new trigger
        
        Args:
            event: Event to listen for
            conditions: List of condition definitions
            actions: List of action definitions
            name: Optional trigger name
            condition_mode: "all" (AND) or "any" (OR)
            enabled: Whether trigger is active
            priority: Higher priority triggers fire first
            max_fires: Maximum times to fire (None = unlimited)
            cooldown_ms: Minimum time between fires
            
        Returns:
            trigger_id: Unique identifier for the trigger
        """
        trigger_id = str(uuid.uuid4())[:8]
        
        # Convert string event to enum
        if isinstance(event, str):
            event = TriggerEvent(event)
        
        # Parse conditions
        parsed_conditions = []
        for cond in conditions:
            if isinstance(cond, TriggerCondition):
                parsed_conditions.append(cond)
            else:
                parsed_conditions.append(TriggerCondition.from_dict(cond))
        
        # Parse actions
        parsed_actions = []
        for action in actions:
            if isinstance(action, TriggerAction):
                parsed_actions.append(action)
            else:
                parsed_actions.append(TriggerAction.from_dict(action))
        
        trigger = Trigger(
            id=trigger_id,
            name=name or f"trigger_{trigger_id}",
            event=event,
            conditions=parsed_conditions,
            actions=parsed_actions,
            condition_mode=condition_mode,
            enabled=enabled,
            priority=priority,
            max_fires=max_fires,
            cooldown_ms=cooldown_ms
        )
        
        self._triggers[trigger_id] = trigger
        self._event_triggers[event].append(trigger_id)
        
        # Sort by priority
        self._event_triggers[event].sort(
            key=lambda tid: self._triggers[tid].priority,
            reverse=True
        )
        
        logger.info(f"Added trigger '{trigger.name}' for event {event.value}")
        return trigger_id
    
    def remove_trigger(self, trigger_id: str) -> bool:
        """
        Remove a trigger
        
        Returns:
            True if removed, False if not found
        """
        trigger = self._triggers.get(trigger_id)
        if not trigger:
            return False
        
        # Remove from event mapping
        if trigger_id in self._event_triggers[trigger.event]:
            self._event_triggers[trigger.event].remove(trigger_id)
        
        del self._triggers[trigger_id]
        logger.info(f"Removed trigger {trigger_id}")
        return True
    
    def enable_trigger(self, trigger_id: str) -> bool:
        """Enable a trigger"""
        trigger = self._triggers.get(trigger_id)
        if trigger:
            trigger.enabled = True
            return True
        return False
    
    def disable_trigger(self, trigger_id: str) -> bool:
        """Disable a trigger"""
        trigger = self._triggers.get(trigger_id)
        if trigger:
            trigger.enabled = False
            return True
        return False
    
    async def evaluate_triggers(
        self,
        event: Union[TriggerEvent, str],
        data: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Evaluate triggers for an event and execute matching actions
        
        Args:
            event: The event that occurred
            data: Event data for condition evaluation
            
        Returns:
            List of results from executed actions
        """
        if isinstance(event, str):
            try:
                event = TriggerEvent(event)
            except ValueError:
                event = TriggerEvent.ON_CUSTOM
        
        results = []
        trigger_ids = self._event_triggers.get(event, [])
        
        for trigger_id in trigger_ids:
            trigger = self._triggers.get(trigger_id)
            if not trigger:
                continue
            
            if not trigger.can_fire():
                continue
            
            if not trigger.evaluate_conditions(data):
                continue
            
            # Trigger fires!
            logger.info(f"Trigger '{trigger.name}' fired for event {event.value}")
            trigger.record_fire()
            
            # Notify hooks
            for hook in self._hooks.get('on_trigger_fire', []):
                try:
                    if asyncio.iscoroutinefunction(hook):
                        await hook(trigger, event, data)
                    else:
                        hook(trigger, event, data)
                except Exception as e:
                    logger.error(f"Hook error: {e}")
            
            # Execute actions
            for action in trigger.actions:
                try:
                    result = await self._execute_action(action, data, trigger)
                    results.append({
                        'trigger_id': trigger_id,
                        'trigger_name': trigger.name,
                        'action': action.action_name,
                        'success': result.get('success', True),
                        'result': result
                    })
                except Exception as e:
                    logger.error(f"Action {action.action_name} failed: {e}")
                    results.append({
                        'trigger_id': trigger_id,
                        'trigger_name': trigger.name,
                        'action': action.action_name,
                        'success': False,
                        'error': str(e)
                    })
        
        return results
    
    async def _execute_action(
        self,
        action: TriggerAction,
        event_data: Dict[str, Any],
        trigger: Trigger
    ) -> Dict[str, Any]:
        """Execute a trigger action"""
        # Interpolate action params with event data
        params = self._interpolate_params(action.params, event_data)
        
        # Add trigger context
        context = {
            'trigger_id': trigger.id,
            'trigger_name': trigger.name,
            'event_data': event_data
        }
        
        if self._action_library:
            result = await self._action_library.execute(action.action_name, params, context)
            return {'success': result.success, 'output': result.output, 'error': result.error}
        else:
            # Simulate execution
            logger.info(f"Would execute action: {action.action_name} with params: {params}")
            return {'success': True, 'simulated': True}
    
    def _interpolate_params(self, params: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        """Interpolate parameter values with event data"""
        result = {}
        for key, value in params.items():
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                var_path = value[2:-1]
                result[key] = self._get_nested_value(data, var_path) or value
            elif isinstance(value, dict):
                result[key] = self._interpolate_params(value, data)
            else:
                result[key] = value
        return result
    
    def _get_nested_value(self, data: Dict[str, Any], path: str) -> Any:
        """Get nested value using dot notation"""
        parts = path.split('.')
        value = data
        for part in parts:
            if isinstance(value, dict):
                value = value.get(part)
            else:
                return None
        return value
    
    def get_trigger(self, trigger_id: str) -> Optional[Dict[str, Any]]:
        """Get trigger details"""
        trigger = self._triggers.get(trigger_id)
        return trigger.to_dict() if trigger else None
    
    def list_triggers(
        self,
        event: Optional[TriggerEvent] = None,
        enabled_only: bool = False
    ) -> List[Dict[str, Any]]:
        """List all triggers, optionally filtered"""
        triggers = list(self._triggers.values())
        
        if event:
            triggers = [t for t in triggers if t.event == event]
        
        if enabled_only:
            triggers = [t for t in triggers if t.enabled]
        
        return [t.to_dict() for t in triggers]
    
    def reset_trigger_stats(self, trigger_id: str) -> bool:
        """Reset fire count and last fired time"""
        trigger = self._triggers.get(trigger_id)
        if trigger:
            trigger.fire_count = 0
            trigger.last_fired = None
            return True
        return False
    
    def get_event_types(self) -> List[str]:
        """Get list of available event types"""
        return [e.value for e in TriggerEvent]
