"""
Task Orchestrator Addon for Swiftfox

This addon provides comprehensive task orchestration capabilities including
priority queuing, parallel execution, and auto-scaling worker pools.

Modules:
    - orchestrator: Priority-based task scheduling with cron support
    - parallel_executor: Parallel execution across multiple targets
    - scaling: Auto-scaling worker pool management

Author: Swiftfox Team
Version: 1.0.0
"""

from .orchestrator import (
    TestOrchestrator,
    TestPriority,
    TestStatus,
    ScheduledTest,
    RetryPolicy,
    create_orchestrator
)

from .parallel_executor import (
    MultiSiteParallel,
    MultiSiteConfig,
    TestStrategy,
    SiteStatus,
    SiteTestResult,
    AggregatedResult,
    SitePerformanceMetrics
)

from .scaling import (
    AutoScalingPool,
    WorkerConfig,
    WorkerStatus,
    ScalingPolicy,
    Worker,
    ScalingEvent,
    PoolMetrics,
    create_auto_scaling_pool
)


__all__ = [
    # Orchestrator
    "TestOrchestrator",
    "TestPriority",
    "TestStatus",
    "ScheduledTest",
    "RetryPolicy",
    "create_orchestrator",

    # Parallel Executor
    "MultiSiteParallel",
    "MultiSiteConfig",
    "TestStrategy",
    "SiteStatus",
    "SiteTestResult",
    "AggregatedResult",
    "SitePerformanceMetrics",

    # Scaling
    "AutoScalingPool",
    "WorkerConfig",
    "WorkerStatus",
    "ScalingPolicy",
    "Worker",
    "ScalingEvent",
    "PoolMetrics",
    "create_auto_scaling_pool"
]

__version__ = "1.0.0"
