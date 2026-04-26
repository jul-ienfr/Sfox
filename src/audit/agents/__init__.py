#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Système multi-agent pour l'audit du code core.
Chaque agent analyse un aspect spécifique du code.
"""

from .base_agent import BaseAgent
from .performance_agent import PerformanceAgent
from .reliability_agent import ReliabilityAgent
from .resources_agent import ResourcesAgent
from .bugs_agent import BugsAgent
from .architecture_agent import ArchitectureAgent
from .coordinator import AuditCoordinator

__all__ = [
    'BaseAgent',
    'PerformanceAgent',
    'ReliabilityAgent',
    'ResourcesAgent',
    'BugsAgent',
    'ArchitectureAgent',
    'AuditCoordinator',
]
