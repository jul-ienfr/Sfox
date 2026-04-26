#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
addon-automation - Workflow automation for Camoufox Optimizer.

Features:
- Workflow editor with triggers and actions
- Conditional logic (if/else)
- Action chaining
- Scheduled execution
- Event-based triggers
- Template workflows

Usage:
    from addons.addon_automation import WorkflowEngine
    
    engine = WorkflowEngine()
    
    # Create a workflow
    workflow = engine.create_workflow(
        name="Auto-retry on failure",
        trigger="on_checkout_failure",
        actions=[
            {"type": "wait", "seconds": 60},
            {"type": "retry_checkout"}
        ]
    )
    
    # Execute manually
    engine.execute_workflow(workflow.id)
"""

import json
import logging
import threading
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum
import uuid

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger
from addons.common.flask_utils import HAS_FLASK, Blueprint, request, jsonify

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
BASE_DIR = _paths["base_dir"]
DATA_DIR = _paths["data_dir"]
logger = setup_logger("addon-automation")

# Paths
CONFIG_PATH = DATA_DIR / "addon_automation_config.json"
WORKFLOWS_PATH = DATA_DIR / "workflows.json"

# Default configuration
DEFAULT_CONFIG = {
    "enabled": True,
    "max_concurrent_workflows": 5,
    "default_timeout_seconds": 300,
    "retry_on_error": True,
    "max_retries": 3
}


class TriggerType(Enum):
    """Workflow trigger types."""
    MANUAL = "manual"
    ON_CHECKOUT_SUCCESS = "on_checkout_success"
    ON_CHECKOUT_FAILURE = "on_checkout_failure"
    SCHEDULE = "schedule"
    WEBHOOK = "webhook"
    FILE_CHANGE = "file_change"
    CONDITION = "condition"


class ActionType(Enum):
    """Workflow action types."""
    WAIT = "wait"
    LOG = "log"
    NOTIFY = "notify"
    RETRY_CHECKOUT = "retry_checkout"
    RUN_SCRIPT = "run_script"
    HTTP_REQUEST = "http_request"
    SET_VARIABLE = "set_variable"
    IF_CONDITION = "if_condition"
    LOOP = "loop"
    STOP = "stop"


@dataclass
class WorkflowAction:
    """Single action in a workflow."""
    id: str
    type: str
    params: Dict[str, Any] = field(default_factory=dict)
    on_success: Optional[str] = None  # Next action ID
    on_failure: Optional[str] = None  # Action ID on failure


@dataclass
class Workflow:
    """Workflow definition."""
    id: str
    name: str
    description: str = ""
    trigger_type: str = "manual"
    trigger_config: Dict[str, Any] = field(default_factory=dict)
    actions: List[WorkflowAction] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_run: Optional[str] = None
    run_count: int = 0


@dataclass
class WorkflowExecution:
    """Execution instance of a workflow."""
    id: str
    workflow_id: str
    started_at: str
    ended_at: Optional[str] = None
    status: str = "running"  # running, completed, failed, cancelled
    current_action: Optional[str] = None
    variables: Dict[str, Any] = field(default_factory=dict)
    logs: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


class WorkflowEngine:
    """
    Execute and manage automation workflows.
    """
    
    def __init__(self, config_path: Path = None):
        """Initialize workflow engine."""
        self.config_path = config_path or CONFIG_PATH
        self.workflows_path = WORKFLOWS_PATH
        self.config = self._load_config()
        self.workflows: Dict[str, Workflow] = {}
        self.executions: Dict[str, WorkflowExecution] = {}
        self._running: Dict[str, threading.Thread] = {}
        self._action_handlers: Dict[str, Callable] = {}
        self._load_workflows()
        self._register_default_handlers()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                return {**DEFAULT_CONFIG, **config}
            except Exception as e:
                logger.warning(f"Could not load config: {e}")
        return DEFAULT_CONFIG.copy()
    
    def _save_config(self):
        """Save configuration to file."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save config: {e}")
    
    def _load_workflows(self):
        """Load workflows from file."""
        if self.workflows_path.exists():
            try:
                with open(self.workflows_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for wf_data in data.get("workflows", []):
                    actions = [WorkflowAction(**a) for a in wf_data.pop("actions", [])]
                    workflow = Workflow(**wf_data, actions=actions)
                    self.workflows[workflow.id] = workflow
            except Exception as e:
                logger.warning(f"Could not load workflows: {e}")
    
    def _save_workflows(self):
        """Save workflows to file."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            data = {
                "workflows": [
                    {
                        **asdict(wf),
                        "actions": [asdict(a) for a in wf.actions]
                    }
                    for wf in self.workflows.values()
                ]
            }
            with open(self.workflows_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save workflows: {e}")
    
    def _register_default_handlers(self):
        """Register default action handlers."""
        self._action_handlers = {
            "wait": self._handle_wait,
            "log": self._handle_log,
            "notify": self._handle_notify,
            "set_variable": self._handle_set_variable,
            "if_condition": self._handle_if_condition,
            "http_request": self._handle_http_request,
            "run_script": self._handle_run_script,
        }
    
    def register_action_handler(self, action_type: str, handler: Callable):
        """Register a custom action handler."""
        self._action_handlers[action_type] = handler
    
    def create_workflow(
        self,
        name: str,
        trigger_type: str = "manual",
        trigger_config: Dict[str, Any] = None,
        actions: List[Dict[str, Any]] = None,
        description: str = ""
    ) -> Workflow:
        """Create a new workflow."""
        workflow_id = str(uuid.uuid4())[:8]
        
        # Convert action dicts to WorkflowAction objects
        action_objects = []
        for i, action_data in enumerate(actions or []):
            action = WorkflowAction(
                id=f"action_{i}",
                type=action_data.get("type", "log"),
                params=action_data.get("params", {}),
                on_success=action_data.get("on_success"),
                on_failure=action_data.get("on_failure")
            )
            action_objects.append(action)
        
        workflow = Workflow(
            id=workflow_id,
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config or {},
            actions=action_objects
        )
        
        self.workflows[workflow_id] = workflow
        self._save_workflows()
        
        return workflow
    
    def update_workflow(
        self,
        workflow_id: str,
        name: str = None,
        trigger_type: str = None,
        trigger_config: Dict[str, Any] = None,
        actions: List[Dict[str, Any]] = None,
        enabled: bool = None
    ) -> Optional[Workflow]:
        """Update an existing workflow."""
        if workflow_id not in self.workflows:
            return None
        
        workflow = self.workflows[workflow_id]
        
        if name is not None:
            workflow.name = name
        if trigger_type is not None:
            workflow.trigger_type = trigger_type
        if trigger_config is not None:
            workflow.trigger_config = trigger_config
        if enabled is not None:
            workflow.enabled = enabled
        if actions is not None:
            workflow.actions = [
                WorkflowAction(
                    id=f"action_{i}",
                    type=a.get("type", "log"),
                    params=a.get("params", {}),
                    on_success=a.get("on_success"),
                    on_failure=a.get("on_failure")
                )
                for i, a in enumerate(actions)
            ]
        
        self._save_workflows()
        return workflow
    
    def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow."""
        if workflow_id in self.workflows:
            del self.workflows[workflow_id]
            self._save_workflows()
            return True
        return False
    
    def execute_workflow(
        self,
        workflow_id: str,
        variables: Dict[str, Any] = None,
        async_mode: bool = True
    ) -> Optional[WorkflowExecution]:
        """
        Execute a workflow.
        
        Args:
            workflow_id: Workflow to execute
            variables: Initial variables for the workflow
            async_mode: Run in background thread
        """
        if workflow_id not in self.workflows:
            return None
        
        workflow = self.workflows[workflow_id]
        
        if not workflow.enabled:
            logger.warning(f"Workflow {workflow_id} is disabled")
            return None
        
        # Check concurrent limit
        running_count = len([e for e in self.executions.values() if e.status == "running"])
        if running_count >= self.config.get("max_concurrent_workflows", 5):
            logger.warning("Max concurrent workflows reached")
            return None
        
        # Create execution
        execution = WorkflowExecution(
            id=str(uuid.uuid4())[:8],
            workflow_id=workflow_id,
            started_at=datetime.now().isoformat(),
            variables={**workflow.variables, **(variables or {})}
        )
        self.executions[execution.id] = execution
        
        # Update workflow stats
        workflow.last_run = execution.started_at
        workflow.run_count += 1
        self._save_workflows()
        
        if async_mode:
            thread = threading.Thread(
                target=self._run_workflow,
                args=(workflow, execution),
                daemon=True
            )
            self._running[execution.id] = thread
            thread.start()
        else:
            self._run_workflow(workflow, execution)
        
        return execution
    
    def _run_workflow(self, workflow: Workflow, execution: WorkflowExecution):
        """Run workflow execution."""
        try:
            current_action_idx = 0
            
            while current_action_idx < len(workflow.actions):
                if execution.status == "cancelled":
                    break
                
                action = workflow.actions[current_action_idx]
                execution.current_action = action.id
                
                self._log_execution(execution, f"Executing action: {action.type}")
                
                try:
                    result = self._execute_action(action, execution)
                    
                    if result.get("stop"):
                        break
                    
                    # Determine next action
                    if action.on_success:
                        # Find action by ID
                        next_idx = next(
                            (i for i, a in enumerate(workflow.actions) if a.id == action.on_success),
                            current_action_idx + 1
                        )
                        current_action_idx = next_idx
                    else:
                        current_action_idx += 1
                        
                except Exception as e:
                    self._log_execution(execution, f"Action failed: {e}", level="error")
                    
                    if action.on_failure:
                        next_idx = next(
                            (i for i, a in enumerate(workflow.actions) if a.id == action.on_failure),
                            -1
                        )
                        if next_idx >= 0:
                            current_action_idx = next_idx
                            continue
                    
                    if not self.config.get("retry_on_error"):
                        execution.status = "failed"
                        execution.error = str(e)
                        break
                    
                    current_action_idx += 1
            
            if execution.status == "running":
                execution.status = "completed"
            
        except Exception as e:
            execution.status = "failed"
            execution.error = str(e)
            logger.error(f"Workflow execution failed: {e}")
        
        finally:
            execution.ended_at = datetime.now().isoformat()
            if execution.id in self._running:
                del self._running[execution.id]
    
    def _execute_action(
        self,
        action: WorkflowAction,
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Execute a single action."""
        handler = self._action_handlers.get(action.type)
        
        if handler:
            return handler(action.params, execution.variables, execution)
        
        self._log_execution(execution, f"Unknown action type: {action.type}", level="warning")
        return {}
    
    def _log_execution(
        self,
        execution: WorkflowExecution,
        message: str,
        level: str = "info"
    ):
        """Add log entry to execution."""
        execution.logs.append({
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message
        })
    
    # Action handlers
    def _handle_wait(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Wait for a specified duration."""
        seconds = params.get("seconds", 1)
        self._log_execution(execution, f"Waiting {seconds} seconds")
        time.sleep(seconds)
        return {}
    
    def _handle_log(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Log a message."""
        message = params.get("message", "")
        level = params.get("level", "info")
        
        # Replace variables in message
        for var_name, var_value in variables.items():
            message = message.replace(f"${{{var_name}}}", str(var_value))
        
        self._log_execution(execution, message, level)
        return {}
    
    def _handle_notify(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Send a notification."""
        channel = params.get("channel", "dashboard")
        message = params.get("message", "")
        
        # Would integrate with addon-notifications
        self._log_execution(execution, f"Notification to {channel}: {message}")
        return {}
    
    def _handle_set_variable(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Set a variable."""
        name = params.get("name", "")
        value = params.get("value", "")
        
        if name:
            variables[name] = value
            execution.variables[name] = value
        
        return {}
    
    def _handle_if_condition(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Evaluate a condition."""
        condition = params.get("condition", "")
        
        # Simple condition evaluation
        # Format: "var_name operator value"
        try:
            parts = condition.split()
            if len(parts) == 3:
                var_name, operator, value = parts
                var_value = variables.get(var_name, "")
                
                if operator == "==":
                    result = str(var_value) == value
                elif operator == "!=":
                    result = str(var_value) != value
                elif operator == ">":
                    result = float(var_value) > float(value)
                elif operator == "<":
                    result = float(var_value) < float(value)
                else:
                    result = False
                
                return {"condition_result": result}
        except Exception:
            pass
        
        return {"condition_result": False}
    
    def _handle_http_request(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Make an HTTP request."""
        try:
            from urllib.request import Request, urlopen
            
            url = params.get("url", "")
            method = params.get("method", "GET")
            headers = params.get("headers", {})
            body = params.get("body")
            
            req = Request(url, method=method, headers=headers)
            if body:
                req.data = body.encode()
            
            with urlopen(req, timeout=30) as resp:
                response_body = resp.read().decode()
                self._log_execution(execution, f"HTTP {method} {url}: {resp.status}")
                return {"response": response_body, "status": resp.status}
                
        except Exception as e:
            self._log_execution(execution, f"HTTP request failed: {e}", level="error")
            return {"error": str(e)}
    
    def _handle_run_script(
        self,
        params: Dict[str, Any],
        variables: Dict[str, Any],
        execution: WorkflowExecution
    ) -> Dict[str, Any]:
        """Run a Python script."""
        script = params.get("script", "")
        
        if not script:
            return {}
        
        try:
            # Create a sandboxed environment
            local_vars = {"variables": variables}
            exec(script, {"__builtins__": {}}, local_vars)
            return local_vars.get("result", {})
        except Exception as e:
            self._log_execution(execution, f"Script error: {e}", level="error")
            return {"error": str(e)}
    
    def cancel_execution(self, execution_id: str) -> bool:
        """Cancel a running execution."""
        if execution_id in self.executions:
            self.executions[execution_id].status = "cancelled"
            return True
        return False
    
    def get_execution(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get execution details."""
        return self.executions.get(execution_id)
    
    def list_workflows(self) -> List[Dict[str, Any]]:
        """List all workflows."""
        return [
            {
                "id": wf.id,
                "name": wf.name,
                "description": wf.description,
                "trigger_type": wf.trigger_type,
                "enabled": wf.enabled,
                "last_run": wf.last_run,
                "run_count": wf.run_count,
                "actions_count": len(wf.actions)
            }
            for wf in self.workflows.values()
        ]
    
    def list_executions(self, workflow_id: str = None) -> List[Dict[str, Any]]:
        """List executions."""
        executions = list(self.executions.values())
        if workflow_id:
            executions = [e for e in executions if e.workflow_id == workflow_id]
        
        return [
            {
                "id": e.id,
                "workflow_id": e.workflow_id,
                "status": e.status,
                "started_at": e.started_at,
                "ended_at": e.ended_at,
                "error": e.error
            }
            for e in executions[-100:]
        ]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get automation statistics."""
        return {
            "total_workflows": len(self.workflows),
            "enabled_workflows": sum(1 for w in self.workflows.values() if w.enabled),
            "total_executions": len(self.executions),
            "running_executions": len([e for e in self.executions.values() if e.status == "running"])
        }
    
    # Trigger handlers
    def trigger_by_event(self, event_name: str, context: Dict[str, Any] = None):
        """Trigger workflows by event name."""
        for workflow in self.workflows.values():
            if workflow.enabled and workflow.trigger_type == event_name:
                self.execute_workflow(workflow.id, variables=context)


# Global instance
_engine: Optional[WorkflowEngine] = None

def get_engine() -> WorkflowEngine:
    """Get or create WorkflowEngine instance."""
    global _engine
    if _engine is None:
        _engine = WorkflowEngine()
    return _engine


# Hook functions for addon system
def _on_checkout_success(profile_name: str, urls: List[str], **kwargs):
    """Hook: Trigger workflows on checkout success."""
    get_engine().trigger_by_event("on_checkout_success", {
        "profile_name": profile_name,
        "urls": urls,
        **kwargs
    })

def _on_checkout_failure(profile_name: str, urls: List[str], **kwargs):
    """Hook: Trigger workflows on checkout failure."""
    get_engine().trigger_by_event("on_checkout_failure", {
        "profile_name": profile_name,
        "urls": urls,
        **kwargs
    })


# Flask API routes
if HAS_FLASK:
    bp = Blueprint('automation', __name__, url_prefix='/api/automation')
    
    @bp.route('/workflows', methods=['GET'])
    def list_workflows():
        return jsonify(get_engine().list_workflows())
    
    @bp.route('/workflows', methods=['POST'])
    def create_workflow():
        data = request.get_json()
        workflow = get_engine().create_workflow(
            name=data.get('name', 'New Workflow'),
            trigger_type=data.get('trigger_type', 'manual'),
            trigger_config=data.get('trigger_config', {}),
            actions=data.get('actions', []),
            description=data.get('description', '')
        )
        return jsonify({"id": workflow.id, "name": workflow.name})
    
    @bp.route('/workflows/<workflow_id>', methods=['GET'])
    def get_workflow(workflow_id):
        workflow = get_engine().workflows.get(workflow_id)
        if workflow:
            return jsonify({
                **asdict(workflow),
                "actions": [asdict(a) for a in workflow.actions]
            })
        return jsonify({"error": "Not found"}), 404
    
    @bp.route('/workflows/<workflow_id>', methods=['PUT'])
    def update_workflow(workflow_id):
        data = request.get_json()
        workflow = get_engine().update_workflow(
            workflow_id,
            name=data.get('name'),
            trigger_type=data.get('trigger_type'),
            trigger_config=data.get('trigger_config'),
            actions=data.get('actions'),
            enabled=data.get('enabled')
        )
        if workflow:
            return jsonify({"success": True})
        return jsonify({"error": "Not found"}), 404
    
    @bp.route('/workflows/<workflow_id>', methods=['DELETE'])
    def delete_workflow(workflow_id):
        success = get_engine().delete_workflow(workflow_id)
        return jsonify({"success": success})
    
    @bp.route('/workflows/<workflow_id>/execute', methods=['POST'])
    def execute_workflow(workflow_id):
        data = request.get_json() or {}
        execution = get_engine().execute_workflow(
            workflow_id,
            variables=data.get('variables', {})
        )
        if execution:
            return jsonify({"execution_id": execution.id})
        return jsonify({"error": "Could not execute workflow"}), 400
    
    @bp.route('/executions', methods=['GET'])
    def list_executions():
        workflow_id = request.args.get('workflow_id')
        return jsonify(get_engine().list_executions(workflow_id))
    
    @bp.route('/executions/<execution_id>', methods=['GET'])
    def get_execution(execution_id):
        execution = get_engine().get_execution(execution_id)
        if execution:
            return jsonify(asdict(execution))
        return jsonify({"error": "Not found"}), 404
    
    @bp.route('/executions/<execution_id>/cancel', methods=['POST'])
    def cancel_execution(execution_id):
        success = get_engine().cancel_execution(execution_id)
        return jsonify({"success": success})
    
    @bp.route('/stats', methods=['GET'])
    def get_stats():
        return jsonify(get_engine().get_stats())


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("addon-automation registered")
    if callable(register_hook):
        register_hook("on_checkout_success", _on_checkout_success)
        register_hook("on_checkout_failure", _on_checkout_failure)
