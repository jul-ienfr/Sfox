# Task Orchestrator Addon

**Version**: 1.0.0
**Author**: Swiftfox Team
**License**: MIT

## Overview

The Task Orchestrator addon provides comprehensive task orchestration capabilities for the Swiftfox framework. It includes priority-based scheduling, parallel execution across multiple targets, and auto-scaling worker pools.

## Features

### 1. Task Orchestrator (`orchestrator.py`)
- **Priority Queue**: URGENT, HIGH, NORMAL, LOW priorities
- **Cron Scheduling**: Schedule tasks with cron expressions
- **Dependencies**: Manage task dependencies
- **Retry Logic**: Configurable retry policies per priority
- **Batch Execution**: Execute multiple tasks in batches
- **Progress Tracking**: Monitor task execution status

### 2. Parallel Executor (`parallel_executor.py`)
- **Multiple Strategies**: ALL, FASTEST, MAJORITY, THRESHOLD, ADAPTIVE
- **Load Balancing**: Intelligent distribution across targets
- **Result Aggregation**: Consolidate results from multiple sources
- **Performance Tracking**: Monitor target performance metrics
- **Circuit Breaker**: Auto-disable failing targets
- **Result Caching**: Cache results with configurable TTL

### 3. Auto-Scaling Pool (`scaling.py`)
- **Horizontal Scaling**: Dynamic worker pool scaling
- **Scaling Policies**: CONSERVATIVE, MODERATE, AGGRESSIVE
- **Load Monitoring**: Real-time load tracking
- **Health Checks**: Automatic worker health monitoring
- **Graceful Shutdown**: Clean worker termination
- **Metrics**: Comprehensive pool metrics

## Installation

```bash
cd addons/addon-task-orchestrator
pip install -r requirements.txt
```

## Quick Start

### Task Orchestrator

```python
from addon_task_orchestrator import TestOrchestrator, TestPriority

# Create orchestrator
orchestrator = TestOrchestrator(max_concurrent=5)

# Schedule tasks
test_id = orchestrator.schedule_test(
    test_config={"data": "test"},
    priority=TestPriority.HIGH
)

# Schedule with cron
test_id = orchestrator.schedule_test(
    test_config={"data": "recurring"},
    priority=TestPriority.NORMAL,
    cron="0 */6 * * *"  # Every 6 hours
)

# Add dependencies
orchestrator.add_dependency(test2_id, depends_on=test1_id)

# Start scheduler
orchestrator.start_scheduler()

# Get status
status = orchestrator.get_queue_status()
print(status)
```

### Parallel Executor

```python
from addon_task_orchestrator import MultiSiteParallel, MultiSiteConfig, TestStrategy

# Configure
config = MultiSiteConfig(
    max_concurrent=5,
    timeout=30.0,
    strategy=TestStrategy.FASTEST,
    enable_load_balancing=True
)

# Create executor
executor = MultiSiteParallel(config)

# Execute parallel tasks
def task_function(data, target):
    # Your task logic here
    return {"result": "success"}

result = executor.test_card_on_sites(
    card={"number": "4111111111111111"},
    sites=["site1", "site2", "site3"],
    test_function=task_function
)

print(f"Success: {result.success}")
print(f"Results: {result.results}")
print(f"Fastest site: {result.fastest_site}")
```

### Auto-Scaling Pool

```python
from addon_task_orchestrator import create_auto_scaling_pool, ScalingPolicy
import asyncio

# Create pool
pool = create_auto_scaling_pool(
    min_workers=2,
    max_workers=10,
    policy=ScalingPolicy.MODERATE
)

# Start pool
await pool.start()

# Distribute work
async def my_task():
    await asyncio.sleep(1)
    return "done"

tasks = [my_task for _ in range(20)]
results = await pool.distribute_work(tasks)

# Check status
status = pool.get_pool_status()
print(f"Workers: {status.total_workers}")
print(f"Load: {status.average_load:.1%}")

# Stop pool
await pool.stop()
```

## Configuration

### Task Orchestrator Configuration

```python
orchestrator = TestOrchestrator(
    max_concurrent=5,  # Maximum concurrent tasks
    data_dir=Path("data/orchestrator")  # Data directory
)
```

### Parallel Executor Configuration

```python
config = MultiSiteConfig(
    max_concurrent=5,
    timeout=30.0,
    strategy=TestStrategy.ALL,
    site_timeout=10.0,
    retry_failed=True,
    max_retries=2,
    enable_load_balancing=True,
    enable_caching=True,
    cache_ttl=300,
    track_performance=True,
    auto_disable_failing=True,
    failure_threshold=5
)
```

### Auto-Scaling Pool Configuration

```python
config = WorkerConfig(
    min_workers=1,
    max_workers=10,
    scale_up_threshold=0.8,
    scale_down_threshold=0.2,
    scale_up_cooldown_seconds=300,
    scale_down_cooldown_seconds=600,
    policy=ScalingPolicy.MODERATE,
    target_load_percentage=0.65
)
```

## Use Cases

### 1. Background Job Processing
- Schedule and execute background tasks
- Priority-based queue management
- Automatic retry on failure

### 2. Multi-Source Data Collection
- Fetch data from multiple sources in parallel
- Return fastest response or wait for consensus
- Handle source failures gracefully

### 3. Load-Balanced Task Distribution
- Distribute tasks across worker pool
- Automatic scaling based on load
- Optimize resource utilization

### 4. Scheduled Task Execution
- Cron-like task scheduling
- Recurring task management
- Task dependency management

## API Reference

See [API Documentation](./docs/api.md) for detailed API reference.

## Examples

Check the `examples/` directory for complete working examples:
- `example_orchestrator.py`: Task orchestration examples
- `example_parallel.py`: Parallel execution examples
- `example_scaling.py`: Auto-scaling pool examples

## Dependencies

- Python 3.8+
- asyncio (standard library)
- No external dependencies for core functionality

## Testing

```bash
pytest tests/
```

## Contributing

Contributions are welcome! Please submit pull requests or open issues on the main Swiftfox repository.

## License

MIT License - See LICENSE file for details.
