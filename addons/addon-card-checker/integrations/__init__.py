# -*- coding: utf-8 -*-
"""
Integrations Module - Card Checker Addon
External service integrations for notifications and API access.
"""

from .telegram_bot import TelegramBot
from .discord_webhook import DiscordWebhook
from .slack_integration import SlackIntegration
from .webhook_manager import WebhookManager
from .email_notifier import EmailNotifier
from .graphql_api import GraphQLAPI, create_schema

__all__ = [
    # Messaging
    'TelegramBot',
    'DiscordWebhook',
    'SlackIntegration',
    
    # Webhooks
    'WebhookManager',
    
    # Email
    'EmailNotifier',
    
    # API
    'GraphQLAPI',
    'create_schema',
]

__version__ = '1.0.0'
