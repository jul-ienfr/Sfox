"""
Workflow Templates - Pre-configured workflow definitions

Provides ready-to-use workflow templates for common automation scenarios.
"""

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class TemplateCategory(Enum):
    """Categories for workflow templates"""
    RETRY = "retry"
    NOTIFICATION = "notification"
    CLEANUP = "cleanup"
    ROUTING = "routing"
    EXPORT = "export"
    CUSTOM = "custom"


@dataclass
class WorkflowTemplate:
    """Template for creating workflows"""
    id: str
    name: str
    description: str
    category: TemplateCategory
    steps: List[Dict[str, Any]]
    triggers: List[Dict[str, Any]] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'category': self.category.value,
            'steps': self.steps,
            'triggers': self.triggers,
            'variables': self.variables,
            'tags': self.tags
        }
    
    def create_workflow_definition(
        self,
        overrides: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create a workflow definition from this template
        
        Args:
            overrides: Optional parameter overrides
            
        Returns:
            Workflow definition ready for WorkflowEngine.create_workflow()
        """
        steps = []
        overrides = overrides or {}
        
        for step in self.steps:
            step_copy = step.copy()
            
            # Apply overrides to params
            if 'params' in step_copy:
                params = step_copy['params'].copy()
                for key, value in params.items():
                    if isinstance(value, str) and value.startswith('{{') and value.endswith('}}'):
                        var_name = value[2:-2].strip()
                        if var_name in overrides:
                            params[key] = overrides[var_name]
                        elif var_name in self.variables:
                            params[key] = self.variables[var_name]
                step_copy['params'] = params
            
            steps.append(step_copy)
        
        return {
            'name': overrides.get('workflow_name', self.name),
            'steps': steps,
            'metadata': {
                'template_id': self.id,
                'template_name': self.name
            }
        }


class WorkflowTemplates:
    """
    Registry of pre-configured workflow templates
    
    Provides templates for common automation scenarios.
    """
    
    def __init__(self):
        """Initialize with built-in templates"""
        self._templates: Dict[str, WorkflowTemplate] = {}
        self._register_builtin_templates()
        logger.info("WorkflowTemplates initialized with built-in templates")
    
    def _register_builtin_templates(self) -> None:
        """Register all built-in templates"""
        
        # Auto-retry on soft decline
        self.register_template(WorkflowTemplate(
            id="auto_retry_soft_decline",
            name="Auto-retry on soft decline",
            description="Automatically retry card checks when a soft decline is received. "
                       "Tries alternative sites with configurable delays.",
            category=TemplateCategory.RETRY,
            steps=[
                {
                    'name': 'log_decline',
                    'action': 'log',
                    'params': {
                        'message': 'Soft decline detected for card ${card}',
                        'level': 'info'
                    }
                },
                {
                    'name': 'wait_before_retry',
                    'action': 'delay',
                    'params': {
                        'duration_ms': '{{retry_delay_ms}}'
                    }
                },
                {
                    'name': 'try_site_1',
                    'action': 'retry_with_site',
                    'params': {
                        'card': '${card}',
                        'site': '{{fallback_site_1}}'
                    },
                    'on_failure': 'continue'
                },
                {
                    'name': 'wait_between_retries',
                    'action': 'delay',
                    'params': {
                        'duration_ms': '{{retry_delay_ms}}'
                    },
                    'condition': 'ctx.get("step_try_site_1_output", {}).get("success") == False'
                },
                {
                    'name': 'try_site_2',
                    'action': 'retry_with_site',
                    'params': {
                        'card': '${card}',
                        'site': '{{fallback_site_2}}'
                    },
                    'condition': 'ctx.get("step_try_site_1_output", {}).get("success") == False',
                    'on_failure': 'continue'
                },
                {
                    'name': 'final_notification',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{notification_channel}}',
                        'message': 'Card ${card} soft decline - retry completed',
                        'title': 'Retry Complete'
                    }
                }
            ],
            triggers=[
                {
                    'event': 'on_soft_decline',
                    'conditions': [],
                    'workflow': True
                }
            ],
            variables={
                'retry_delay_ms': 5000,
                'fallback_site_1': 'site_b',
                'fallback_site_2': 'site_c',
                'notification_channel': 'console'
            },
            tags=['retry', 'soft-decline', 'auto']
        ))
        
        # Notify on success
        self.register_template(WorkflowTemplate(
            id="notify_on_success",
            name="Notify on success",
            description="Send notifications when a card check succeeds. "
                       "Supports multiple notification channels.",
            category=TemplateCategory.NOTIFICATION,
            steps=[
                {
                    'name': 'format_message',
                    'action': 'set_variable',
                    'params': {
                        'name': 'formatted_message',
                        'value': '✅ LIVE: ${card}\nSite: ${site}\nBalance: ${balance}'
                    }
                },
                {
                    'name': 'send_primary_notification',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{primary_channel}}',
                        'message': '${formatted_message}',
                        'title': 'Card Live!',
                        'priority': 'high'
                    }
                },
                {
                    'name': 'send_backup_notification',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{backup_channel}}',
                        'message': '${formatted_message}',
                        'title': 'Card Live!'
                    },
                    'condition': '"{{backup_channel}}" != ""',
                    'on_failure': 'continue'
                },
                {
                    'name': 'log_success',
                    'action': 'append_to_file',
                    'params': {
                        'filepath': '{{log_file}}',
                        'content': '${card}|${site}|${balance}|${timestamp}'
                    }
                }
            ],
            triggers=[
                {
                    'event': 'on_success',
                    'conditions': [],
                    'workflow': True
                }
            ],
            variables={
                'primary_channel': 'console',
                'backup_channel': '',
                'log_file': 'logs/live_cards.txt'
            },
            tags=['notification', 'success', 'live']
        ))
        
        # Blacklist after N failures
        self.register_template(WorkflowTemplate(
            id="blacklist_after_failures",
            name="Blacklist after 3 failures",
            description="Automatically blacklist cards that fail multiple times. "
                       "Configurable failure threshold.",
            category=TemplateCategory.CLEANUP,
            steps=[
                {
                    'name': 'check_failure_count',
                    'action': 'set_variable',
                    'params': {
                        'name': 'should_blacklist',
                        'value': '${failure_count} >= {{max_failures}}'
                    }
                },
                {
                    'name': 'blacklist_card',
                    'action': 'blacklist_card',
                    'params': {
                        'card': '${card}',
                        'reason': 'Auto-blacklisted after {{max_failures}} failures'
                    },
                    'condition': 'ctx.get("failure_count", 0) >= {{max_failures}}'
                },
                {
                    'name': 'remove_from_queue',
                    'action': 'remove_from_queue',
                    'params': {
                        'card': '${card}'
                    },
                    'condition': 'ctx.get("failure_count", 0) >= {{max_failures}}'
                },
                {
                    'name': 'notify_blacklist',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{notification_channel}}',
                        'message': 'Card ${card} blacklisted after ${failure_count} failures',
                        'title': 'Card Blacklisted'
                    },
                    'condition': 'ctx.get("failure_count", 0) >= {{max_failures}}'
                },
                {
                    'name': 'log_blacklist',
                    'action': 'log',
                    'params': {
                        'message': 'Blacklisted ${card} - failure count: ${failure_count}',
                        'level': 'warning'
                    },
                    'condition': 'ctx.get("failure_count", 0) >= {{max_failures}}'
                }
            ],
            triggers=[
                {
                    'event': 'on_failure',
                    'conditions': [
                        {'field': 'failure_count', 'operator': 'gte', 'value': 3}
                    ],
                    'workflow': True
                }
            ],
            variables={
                'max_failures': 3,
                'notification_channel': 'console'
            },
            tags=['blacklist', 'cleanup', 'failures', 'auto']
        ))
        
        # Try next site on failure
        self.register_template(WorkflowTemplate(
            id="try_next_site_on_failure",
            name="Try next site on failure",
            description="When a site fails, automatically try the next site in the rotation. "
                       "Supports priority-based site selection.",
            category=TemplateCategory.ROUTING,
            steps=[
                {
                    'name': 'log_failure',
                    'action': 'log',
                    'params': {
                        'message': 'Site ${site} failed for card ${card}, trying next site',
                        'level': 'info'
                    }
                },
                {
                    'name': 'select_next_site',
                    'action': 'set_variable',
                    'params': {
                        'name': 'next_site',
                        'value': '{{site_rotation}}'  # Will be resolved by selector
                    }
                },
                {
                    'name': 'delay_before_retry',
                    'action': 'delay',
                    'params': {
                        'duration_ms': '{{delay_between_sites_ms}}'
                    }
                },
                {
                    'name': 'add_to_next_site_queue',
                    'action': 'add_to_queue',
                    'params': {
                        'card': '${card}',
                        'site': '${next_site}',
                        'priority': '{{retry_priority}}'
                    }
                },
                {
                    'name': 'notify_retry',
                    'action': 'send_notification',
                    'params': {
                        'channel': 'log',
                        'message': 'Queued ${card} for retry on ${next_site}'
                    },
                    'condition': '{{verbose_logging}} == True'
                }
            ],
            triggers=[
                {
                    'event': 'on_failure',
                    'conditions': [
                        {'field': 'sites_tried', 'operator': 'lt', 'value': 5}
                    ],
                    'workflow': True
                }
            ],
            variables={
                'site_rotation': 'site_b',
                'delay_between_sites_ms': 3000,
                'retry_priority': 5,
                'verbose_logging': False
            },
            tags=['routing', 'site-rotation', 'retry', 'auto']
        ))
        
        # Export on batch complete
        self.register_template(WorkflowTemplate(
            id="export_on_batch_complete",
            name="Export results on batch complete",
            description="Automatically export all results when a batch processing completes. "
                       "Supports multiple export formats.",
            category=TemplateCategory.EXPORT,
            steps=[
                {
                    'name': 'export_live_json',
                    'action': 'export_results',
                    'params': {
                        'format': 'json',
                        'filter': 'live',
                        'filepath': 'exports/batch_${batch_id}_live.json'
                    }
                },
                {
                    'name': 'export_all_csv',
                    'action': 'export_results',
                    'params': {
                        'format': 'csv',
                        'filter': 'all',
                        'filepath': 'exports/batch_${batch_id}_all.csv'
                    },
                    'condition': '{{export_all_csv}} == True'
                },
                {
                    'name': 'export_live_txt',
                    'action': 'export_results',
                    'params': {
                        'format': 'txt',
                        'filter': 'live',
                        'filepath': 'exports/batch_${batch_id}_live.txt'
                    }
                },
                {
                    'name': 'send_completion_notification',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{notification_channel}}',
                        'message': 'Batch ${batch_id} complete!\nTotal: ${total_cards}\nLive: ${live_count}\nDead: ${dead_count}',
                        'title': 'Batch Complete',
                        'priority': 'high'
                    }
                },
                {
                    'name': 'run_post_export_script',
                    'action': 'run_script',
                    'params': {
                        'script_path': '{{post_export_script}}',
                        'args': ['${batch_id}']
                    },
                    'condition': '"{{post_export_script}}" != ""',
                    'on_failure': 'continue'
                }
            ],
            triggers=[
                {
                    'event': 'on_batch_complete',
                    'conditions': [],
                    'workflow': True
                }
            ],
            variables={
                'export_all_csv': True,
                'notification_channel': 'console',
                'post_export_script': ''
            },
            tags=['export', 'batch', 'notification']
        ))
        
        # Balance threshold alert
        self.register_template(WorkflowTemplate(
            id="balance_threshold_alert",
            name="High balance alert",
            description="Send priority notification when a card with high balance is found.",
            category=TemplateCategory.NOTIFICATION,
            steps=[
                {
                    'name': 'urgent_notification',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{urgent_channel}}',
                        'message': '🔥 HIGH BALANCE FOUND!\n\nCard: ${card}\nBalance: $${balance}\nSite: ${site}',
                        'title': '💰 High Balance Alert',
                        'priority': 'urgent'
                    }
                },
                {
                    'name': 'backup_notification',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{backup_channel}}',
                        'message': 'High balance: ${card} - $${balance}'
                    },
                    'on_failure': 'continue'
                },
                {
                    'name': 'log_high_balance',
                    'action': 'append_to_file',
                    'params': {
                        'filepath': 'logs/high_balance.txt',
                        'content': '${timestamp}|${card}|${balance}|${site}'
                    }
                }
            ],
            triggers=[
                {
                    'event': 'on_balance_found',
                    'conditions': [
                        {'field': 'balance', 'operator': 'gte', 'value': 100}
                    ],
                    'workflow': True
                }
            ],
            variables={
                'min_balance': 100,
                'urgent_channel': 'console',
                'backup_channel': 'log'
            },
            tags=['notification', 'balance', 'alert', 'priority']
        ))
        
        # 3DS handler
        self.register_template(WorkflowTemplate(
            id="handle_3ds",
            name="Handle 3DS challenge",
            description="Workflow for handling 3DS authentication challenges.",
            category=TemplateCategory.ROUTING,
            steps=[
                {
                    'name': 'log_3ds',
                    'action': 'log',
                    'params': {
                        'message': '3DS challenge detected for ${card} on ${site}',
                        'level': 'info'
                    }
                },
                {
                    'name': 'notify_3ds',
                    'action': 'send_notification',
                    'params': {
                        'channel': '{{notification_channel}}',
                        'message': '⚠️ 3DS Required\nCard: ${card}\nSite: ${site}',
                        'title': '3DS Challenge'
                    },
                    'condition': '{{notify_on_3ds}} == True'
                },
                {
                    'name': 'route_to_3ds_handler',
                    'action': 'add_to_queue',
                    'params': {
                        'card': '${card}',
                        'site': '{{3ds_handler_site}}',
                        'priority': 10
                    },
                    'condition': '"{{3ds_handler_site}}" != ""'
                },
                {
                    'name': 'log_3ds_card',
                    'action': 'append_to_file',
                    'params': {
                        'filepath': 'logs/3ds_cards.txt',
                        'content': '${card}|${site}|${timestamp}'
                    }
                }
            ],
            triggers=[
                {
                    'event': 'on_3ds',
                    'conditions': [],
                    'workflow': True
                }
            ],
            variables={
                'notify_on_3ds': True,
                'notification_channel': 'console',
                '3ds_handler_site': ''
            },
            tags=['3ds', 'routing', 'authentication']
        ))
        
        # Rate limit handler
        self.register_template(WorkflowTemplate(
            id="handle_rate_limit",
            name="Handle rate limiting",
            description="Slow down and redistribute when rate limits are hit.",
            category=TemplateCategory.ROUTING,
            steps=[
                {
                    'name': 'log_rate_limit',
                    'action': 'log',
                    'params': {
                        'message': 'Rate limit hit on ${site} - slowing down',
                        'level': 'warning'
                    }
                },
                {
                    'name': 'wait_cooldown',
                    'action': 'delay',
                    'params': {
                        'duration_ms': '{{cooldown_ms}}'
                    }
                },
                {
                    'name': 'redistribute_queue',
                    'action': 'add_to_queue',
                    'params': {
                        'card': '${card}',
                        'site': '{{alternative_site}}',
                        'priority': 0
                    },
                    'condition': '"{{alternative_site}}" != ""'
                },
                {
                    'name': 'notify_rate_limit',
                    'action': 'send_notification',
                    'params': {
                        'channel': 'log',
                        'message': 'Rate limit on ${site} - redistributed to {{alternative_site}}'
                    }
                }
            ],
            triggers=[
                {
                    'event': 'on_rate_limit',
                    'conditions': [],
                    'workflow': True
                }
            ],
            variables={
                'cooldown_ms': 60000,
                'alternative_site': ''
            },
            tags=['rate-limit', 'routing', 'cooldown']
        ))
    
    def register_template(self, template: WorkflowTemplate) -> None:
        """Register a workflow template"""
        self._templates[template.id] = template
        logger.debug(f"Registered template: {template.id}")
    
    def get_template(self, template_id: str) -> Optional[WorkflowTemplate]:
        """Get a template by ID"""
        return self._templates.get(template_id)
    
    def list_templates(
        self,
        category: Optional[TemplateCategory] = None,
        tags: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """List available templates"""
        templates = list(self._templates.values())
        
        if category:
            templates = [t for t in templates if t.category == category]
        
        if tags:
            templates = [t for t in templates if any(tag in t.tags for tag in tags)]
        
        return [t.to_dict() for t in templates]
    
    def create_from_template(
        self,
        template_id: str,
        overrides: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Create a workflow definition from a template
        
        Args:
            template_id: ID of the template to use
            overrides: Optional variable overrides
            
        Returns:
            Workflow definition or None if template not found
        """
        template = self._templates.get(template_id)
        if not template:
            return None
        
        return template.create_workflow_definition(overrides)
    
    def get_categories(self) -> List[str]:
        """Get list of template categories"""
        return [c.value for c in TemplateCategory]
    
    def search_templates(self, query: str) -> List[Dict[str, Any]]:
        """Search templates by name, description, or tags"""
        query = query.lower()
        results = []
        
        for template in self._templates.values():
            if (query in template.name.lower() or
                query in template.description.lower() or
                any(query in tag.lower() for tag in template.tags)):
                results.append(template.to_dict())
        
        return results
    
    def export_template(self, template_id: str) -> Optional[str]:
        """Export a template as JSON string"""
        import json
        template = self._templates.get(template_id)
        if not template:
            return None
        return json.dumps(template.to_dict(), indent=2)
    
    def import_template(self, template_json: str) -> Optional[str]:
        """Import a template from JSON string"""
        import json
        try:
            data = json.loads(template_json)
            template = WorkflowTemplate(
                id=data['id'],
                name=data['name'],
                description=data['description'],
                category=TemplateCategory(data['category']),
                steps=data['steps'],
                triggers=data.get('triggers', []),
                variables=data.get('variables', {}),
                tags=data.get('tags', [])
            )
            self.register_template(template)
            return template.id
        except Exception as e:
            logger.error(f"Failed to import template: {e}")
            return None
