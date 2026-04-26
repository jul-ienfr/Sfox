"""
Workflow Engine - Core execution engine for multi-step workflows

Provides workflow creation, execution, pause/resume and status tracking.
"""

import asyncio
import uuid
import logging
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Callable, Awaitable
from datetime import datetime
import copy

logger = logging.getLogger(__name__)


class WorkflowStatus(Enum):
    """Status of a workflow execution"""
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(Enum):
    """Status of a workflow step"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StepResult:
    """Result of a workflow step execution"""
    success: bool
    output: Any = None
    error: Optional[str] = None
    duration_ms: float = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowStep:
    """Definition of a workflow step"""
    name: str
    action: str  # Action name from ActionLibrary
    params: Dict[str, Any] = field(default_factory=dict)
    condition: Optional[str] = None  # Python expression to evaluate
    on_failure: str = "stop"  # "stop", "continue", "retry", "goto:step_name"
    max_retries: int = 0
    retry_delay_ms: int = 1000
    timeout_ms: Optional[int] = None
    
    # Runtime state
    status: StepStatus = StepStatus.PENDING
    result: Optional[StepResult] = None
    retry_count: int = 0


@dataclass
class Workflow:
    """Workflow definition and state"""
    id: str
    name: str
    steps: List[WorkflowStep]
    status: WorkflowStatus = WorkflowStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    current_step_index: int = 0
    context: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def current_step(self) -> Optional[WorkflowStep]:
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None
    
    @property
    def progress(self) -> float:
        if not self.steps:
            return 0.0
        completed = sum(1 for s in self.steps if s.status == StepStatus.COMPLETED)
        return (completed / len(self.steps)) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'status': self.status.value,
            'progress': self.progress,
            'current_step': self.current_step.name if self.current_step else None,
            'steps': [
                {
                    'name': s.name,
                    'action': s.action,
                    'status': s.status.value,
                    'retry_count': s.retry_count
                }
                for s in self.steps
            ],
            'created_at': self.created_at.isoformat(),
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'error': self.error
        }


class WorkflowEngine:
    """
    Core workflow execution engine
    
    Manages workflow lifecycle: creation, execution, pause/resume, status tracking
    """
    
    def __init__(self, action_library=None):
        """
        Initialize the workflow engine
        
        Args:
            action_library: ActionLibrary instance for executing actions
        """
        self._workflows: Dict[str, Workflow] = {}
        self._running_tasks: Dict[str, asyncio.Task] = {}
        self._pause_events: Dict[str, asyncio.Event] = {}
        self._action_library = action_library
        self._hooks: Dict[str, List[Callable]] = {
            'on_workflow_start': [],
            'on_workflow_complete': [],
            'on_workflow_fail': [],
            'on_step_start': [],
            'on_step_complete': [],
            'on_step_fail': [],
        }
        logger.info("WorkflowEngine initialized")

    @staticmethod
    def _safe_eval_condition(condition: str, context: Dict[str, Any]) -> bool:
        """
        Safely evaluate a workflow step condition without using eval().

        Supports simple expressions like:
        - "ctx.get('key') == 'value'"
        - "ctx.get('count', 0) > 5"
        - "ctx.get('status') != 'failed'"
        - "ctx.get('retry', 0) < 3"
        - "True" / "False"
        """
        import ast
        import operator

        condition = condition.strip()

        # Direct boolean literals
        if condition in ('True', 'true', '1'):
            return True
        if condition in ('False', 'false', '0'):
            return False

        # Allowed comparison operators
        ops = {
            ast.Eq: operator.eq,
            ast.NotEq: operator.ne,
            ast.Lt: operator.lt,
            ast.LtE: operator.le,
            ast.Gt: operator.gt,
            ast.GtE: operator.ge,
            ast.In: lambda a, b: a in b,
            ast.NotIn: lambda a, b: a not in b,
            ast.Is: operator.is_,
            ast.IsNot: operator.is_not,
        }

        bool_ops = {
            ast.And: all,
            ast.Or: any,
        }

        unary_ops = {
            ast.Not: operator.not_,
        }

        def _resolve(node):
            """Recursively resolve AST nodes to values."""
            if isinstance(node, ast.Constant):
                return node.value
            elif isinstance(node, ast.Name):
                if node.id == 'ctx':
                    return context
                elif node.id == 'True':
                    return True
                elif node.id == 'False':
                    return False
                elif node.id == 'None':
                    return None
                raise ValueError(f"Unknown variable: {node.id}")
            elif isinstance(node, ast.Attribute):
                # Not allowed for safety
                raise ValueError(f"Attribute access not allowed: {ast.dump(node)}")
            elif isinstance(node, ast.Call):
                func = node.func
                # Only allow ctx.get()
                if (isinstance(func, ast.Attribute) and
                    func.attr == 'get' and
                    isinstance(func.value, ast.Name) and
                    func.value.id == 'ctx'):
                    args = [_resolve(a) for a in node.args]
                    return context.get(*args)
                # Allow len(ctx.get(...))
                if isinstance(func, ast.Name) and func.id == 'len':
                    args = [_resolve(a) for a in node.args]
                    return len(args[0]) if args else 0
                raise ValueError(f"Function call not allowed: {ast.dump(node)}")
            elif isinstance(node, ast.Compare):
                left = _resolve(node.left)
                for op_node, comparator in zip(node.ops, node.comparators):
                    op_func = ops.get(type(op_node))
                    if not op_func:
                        raise ValueError(f"Unsupported operator: {type(op_node).__name__}")
                    right = _resolve(comparator)
                    if not op_func(left, right):
                        return False
                    left = right
                return True
            elif isinstance(node, ast.BoolOp):
                op_func = bool_ops.get(type(node.op))
                if not op_func:
                    raise ValueError(f"Unsupported bool op: {type(node.op).__name__}")
                return op_func(_resolve(v) for v in node.values)
            elif isinstance(node, ast.UnaryOp):
                op_func = unary_ops.get(type(node.op))
                if not op_func:
                    raise ValueError(f"Unsupported unary op: {type(node.op).__name__}")
                return op_func(_resolve(node.operand))
            elif isinstance(node, ast.List):
                return [_resolve(e) for e in node.elts]
            elif isinstance(node, ast.Tuple):
                return tuple(_resolve(e) for e in node.elts)
            elif isinstance(node, ast.Subscript):
                value = _resolve(node.value)
                sl = _resolve(node.slice)
                return value[sl]
            else:
                raise ValueError(f"Unsupported expression: {type(node).__name__}")

        try:
            tree = ast.parse(condition, mode='eval')
            return bool(_resolve(tree.body))
        except (SyntaxError, ValueError) as e:
            logger.warning(f"Failed to safely evaluate condition '{condition}': {e}")
            raise

    def set_action_library(self, action_library) -> None:
        """Set the action library for executing actions"""
        self._action_library = action_library
    
    def register_hook(self, event: str, callback: Callable) -> None:
        """Register a hook callback for workflow events"""
        if event in self._hooks:
            self._hooks[event].append(callback)
    
    async def _trigger_hooks(self, event: str, *args, **kwargs) -> None:
        """Trigger all registered hooks for an event"""
        for callback in self._hooks.get(event, []):
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(*args, **kwargs)
                else:
                    callback(*args, **kwargs)
            except Exception as e:
                logger.error(f"Hook error for {event}: {e}")
    
    def create_workflow(
        self,
        name: str,
        steps: List[Dict[str, Any]],
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Create a new workflow
        
        Args:
            name: Human-readable workflow name
            steps: List of step definitions
            metadata: Optional metadata to attach
            
        Returns:
            workflow_id: Unique identifier for the workflow
        """
        workflow_id = str(uuid.uuid4())[:8]
        
        workflow_steps = []
        for step_def in steps:
            step = WorkflowStep(
                name=step_def.get('name', f"step_{len(workflow_steps)+1}"),
                action=step_def['action'],
                params=step_def.get('params', {}),
                condition=step_def.get('condition'),
                on_failure=step_def.get('on_failure', 'stop'),
                max_retries=step_def.get('max_retries', 0),
                retry_delay_ms=step_def.get('retry_delay_ms', 1000),
                timeout_ms=step_def.get('timeout_ms')
            )
            workflow_steps.append(step)
        
        workflow = Workflow(
            id=workflow_id,
            name=name,
            steps=workflow_steps,
            metadata=metadata or {}
        )
        
        self._workflows[workflow_id] = workflow
        logger.info(f"Created workflow '{name}' with id {workflow_id}, {len(steps)} steps")
        
        return workflow_id
    
    async def execute_workflow(
        self,
        workflow_id: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute a workflow
        
        Args:
            workflow_id: ID of the workflow to execute
            context: Initial context/variables for the workflow
            
        Returns:
            Result dictionary with status and outputs
        """
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        if workflow.status == WorkflowStatus.RUNNING:
            raise ValueError(f"Workflow {workflow_id} is already running")
        
        # Initialize execution state
        workflow.status = WorkflowStatus.RUNNING
        workflow.started_at = datetime.now()
        workflow.context = context or {}
        workflow.current_step_index = 0
        
        # Reset step statuses
        for step in workflow.steps:
            step.status = StepStatus.PENDING
            step.result = None
            step.retry_count = 0
        
        # Create pause event
        self._pause_events[workflow_id] = asyncio.Event()
        self._pause_events[workflow_id].set()  # Not paused initially
        
        await self._trigger_hooks('on_workflow_start', workflow)
        
        try:
            # Execute each step
            while workflow.current_step_index < len(workflow.steps):
                # Check for pause
                await self._pause_events[workflow_id].wait()
                
                if workflow.status == WorkflowStatus.CANCELLED:
                    break
                
                step = workflow.steps[workflow.current_step_index]
                
                # Check step condition
                if step.condition:
                    try:
                        should_run = self._safe_eval_condition(step.condition, workflow.context)
                        if not should_run:
                            step.status = StepStatus.SKIPPED
                            workflow.current_step_index += 1
                            continue
                    except Exception as e:
                        logger.warning(f"Condition eval error: {e}, running step anyway")
                
                # Execute step with retries
                result = await self._execute_step(workflow, step)
                
                if not result.success:
                    # Handle failure based on on_failure policy
                    if step.on_failure == "stop":
                        workflow.status = WorkflowStatus.FAILED
                        workflow.error = result.error
                        await self._trigger_hooks('on_workflow_fail', workflow, result.error)
                        break
                    elif step.on_failure == "continue":
                        pass  # Continue to next step
                    elif step.on_failure.startswith("goto:"):
                        target_step = step.on_failure.split(":", 1)[1]
                        for i, s in enumerate(workflow.steps):
                            if s.name == target_step:
                                workflow.current_step_index = i - 1  # Will be incremented
                                break
                
                workflow.current_step_index += 1
            
            # Workflow completed
            if workflow.status == WorkflowStatus.RUNNING:
                workflow.status = WorkflowStatus.COMPLETED
                workflow.completed_at = datetime.now()
                await self._trigger_hooks('on_workflow_complete', workflow)
            
        except asyncio.CancelledError:
            workflow.status = WorkflowStatus.CANCELLED
            logger.info(f"Workflow {workflow_id} cancelled")
        except Exception as e:
            workflow.status = WorkflowStatus.FAILED
            workflow.error = str(e)
            logger.error(f"Workflow {workflow_id} failed: {e}")
            await self._trigger_hooks('on_workflow_fail', workflow, str(e))
        finally:
            self._pause_events.pop(workflow_id, None)
            self._running_tasks.pop(workflow_id, None)
        
        return {
            'workflow_id': workflow_id,
            'status': workflow.status.value,
            'progress': workflow.progress,
            'context': workflow.context,
            'error': workflow.error
        }
    
    async def _execute_step(self, workflow: Workflow, step: WorkflowStep) -> StepResult:
        """Execute a single workflow step with retry logic"""
        step.status = StepStatus.RUNNING
        await self._trigger_hooks('on_step_start', workflow, step)
        
        start_time = datetime.now()
        
        while True:
            try:
                # Execute the action
                if self._action_library:
                    # Interpolate params with context
                    params = self._interpolate_params(step.params, workflow.context)
                    
                    # Execute with optional timeout
                    if step.timeout_ms:
                        result = await asyncio.wait_for(
                            self._action_library.execute(step.action, params, workflow.context),
                            timeout=step.timeout_ms / 1000
                        )
                    else:
                        result = await self._action_library.execute(step.action, params, workflow.context)
                else:
                    # No action library, simulate success
                    result = StepResult(success=True, output=None)
                
                duration = (datetime.now() - start_time).total_seconds() * 1000
                result.duration_ms = duration
                
                if result.success:
                    step.status = StepStatus.COMPLETED
                    step.result = result
                    # Store output in context
                    if result.output is not None:
                        workflow.context[f"step_{step.name}_output"] = result.output
                    await self._trigger_hooks('on_step_complete', workflow, step, result)
                    return result
                else:
                    raise Exception(result.error or "Step failed")
                    
            except asyncio.TimeoutError:
                result = StepResult(
                    success=False,
                    error=f"Step timed out after {step.timeout_ms}ms",
                    duration_ms=(datetime.now() - start_time).total_seconds() * 1000
                )
            except Exception as e:
                result = StepResult(
                    success=False,
                    error=str(e),
                    duration_ms=(datetime.now() - start_time).total_seconds() * 1000
                )
            
            # Check retry
            step.retry_count += 1
            if step.retry_count <= step.max_retries:
                logger.info(f"Retrying step {step.name} ({step.retry_count}/{step.max_retries})")
                await asyncio.sleep(step.retry_delay_ms / 1000)
                continue
            
            # Max retries exceeded
            step.status = StepStatus.FAILED
            step.result = result
            await self._trigger_hooks('on_step_fail', workflow, step, result)
            return result
    
    def _interpolate_params(self, params: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Interpolate parameter values with context variables"""
        result = {}
        for key, value in params.items():
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                var_name = value[2:-1]
                result[key] = context.get(var_name, value)
            elif isinstance(value, str) and "${" in value:
                # Simple string interpolation
                result[key] = value
                for ctx_key, ctx_val in context.items():
                    result[key] = result[key].replace(f"${{{ctx_key}}}", str(ctx_val))
            elif isinstance(value, dict):
                result[key] = self._interpolate_params(value, context)
            else:
                result[key] = value
        return result
    
    def pause_workflow(self, workflow_id: str) -> bool:
        """
        Pause a running workflow
        
        Returns:
            True if paused successfully, False otherwise
        """
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return False
        
        if workflow.status != WorkflowStatus.RUNNING:
            return False
        
        if workflow_id in self._pause_events:
            self._pause_events[workflow_id].clear()
            workflow.status = WorkflowStatus.PAUSED
            logger.info(f"Workflow {workflow_id} paused")
            return True
        
        return False
    
    def resume_workflow(self, workflow_id: str) -> bool:
        """
        Resume a paused workflow
        
        Returns:
            True if resumed successfully, False otherwise
        """
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return False
        
        if workflow.status != WorkflowStatus.PAUSED:
            return False
        
        if workflow_id in self._pause_events:
            workflow.status = WorkflowStatus.RUNNING
            self._pause_events[workflow_id].set()
            logger.info(f"Workflow {workflow_id} resumed")
            return True
        
        return False
    
    def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a workflow execution"""
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return False
        
        if workflow.status not in (WorkflowStatus.RUNNING, WorkflowStatus.PAUSED):
            return False
        
        workflow.status = WorkflowStatus.CANCELLED
        
        # Resume if paused so it can exit
        if workflow_id in self._pause_events:
            self._pause_events[workflow_id].set()
        
        # Cancel the task if running
        if workflow_id in self._running_tasks:
            self._running_tasks[workflow_id].cancel()
        
        logger.info(f"Workflow {workflow_id} cancelled")
        return True
    
    def get_workflow_status(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the current status of a workflow
        
        Returns:
            Status dictionary or None if not found
        """
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return None
        
        return workflow.to_dict()
    
    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        """Get workflow instance by ID"""
        return self._workflows.get(workflow_id)
    
    def list_workflows(
        self,
        status: Optional[WorkflowStatus] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """List workflows, optionally filtered by status"""
        workflows = list(self._workflows.values())
        
        if status:
            workflows = [w for w in workflows if w.status == status]
        
        # Sort by created_at descending
        workflows.sort(key=lambda w: w.created_at, reverse=True)
        
        return [w.to_dict() for w in workflows[:limit]]
    
    def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow (must not be running)"""
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return False
        
        if workflow.status == WorkflowStatus.RUNNING:
            return False
        
        del self._workflows[workflow_id]
        return True
    
    def clone_workflow(self, workflow_id: str, new_name: Optional[str] = None) -> Optional[str]:
        """Clone an existing workflow"""
        workflow = self._workflows.get(workflow_id)
        if not workflow:
            return None
        
        steps = [
            {
                'name': s.name,
                'action': s.action,
                'params': copy.deepcopy(s.params),
                'condition': s.condition,
                'on_failure': s.on_failure,
                'max_retries': s.max_retries,
                'retry_delay_ms': s.retry_delay_ms,
                'timeout_ms': s.timeout_ms
            }
            for s in workflow.steps
        ]
        
        return self.create_workflow(
            name=new_name or f"{workflow.name} (copy)",
            steps=steps,
            metadata=copy.deepcopy(workflow.metadata)
        )
