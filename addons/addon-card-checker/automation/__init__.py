"""
Automation & Workflow Module for Card Checker Addon

This module provides workflow automation capabilities including:
- Workflow engine for defining and executing multi-step processes
- Trigger management for event-driven automation
- Action library with pre-built actions
- Workflow templates for common scenarios
- Scheduling for time-based workflow execution
"""

from .workflow_engine import (
    WorkflowEngine,
    Workflow,
    WorkflowStep,
    WorkflowStatus,
    StepResult
)

from .trigger_manager import (
    TriggerManager,
    Trigger,
    TriggerCondition,
    TriggerEvent
)

from .action_library import (
    ActionLibrary,
    Action,
    ActionResult
)

from .workflow_templates import (
    WorkflowTemplates,
    WorkflowTemplate
)

from .scheduler import (
    WorkflowScheduler,
    ScheduledWorkflow,
    ScheduleStatus
)

__all__ = [
    # Workflow Engine
    'WorkflowEngine',
    'Workflow',
    'WorkflowStep',
    'WorkflowStatus',
    'StepResult',
    
    # Trigger Manager
    'TriggerManager',
    'Trigger',
    'TriggerCondition',
    'TriggerEvent',
    
    # Action Library
    'ActionLibrary',
    'Action',
    'ActionResult',
    
    # Templates
    'WorkflowTemplates',
    'WorkflowTemplate',
    
    # Scheduler
    'WorkflowScheduler',
    'ScheduledWorkflow',
    'ScheduleStatus',
]

__version__ = '1.0.0'
