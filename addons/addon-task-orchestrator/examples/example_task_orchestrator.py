"""
Example: Task Orchestrator Usage

This example demonstrates how to use the Task Orchestrator addon
for priority-based task scheduling, cron jobs, and dependencies.
"""

import asyncio
import json
import time
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from orchestrator import TestOrchestrator, TestPriority


def main():
    """Run task orchestrator examples."""
    print("=== Task Orchestrator Examples ===\n")

    # Create orchestrator
    orchestrator = TestOrchestrator(max_concurrent=3, data_dir=Path("data/orchestrator"))

    # Example 1: Schedule high-priority task
    print("1. Scheduling high-priority task...")
    task1_id = orchestrator.schedule_test(
        test_config={"task": "important", "data": "critical"},
        priority=TestPriority.HIGH
    )
    print(f"   Scheduled task: {task1_id}\n")

    # Example 2: Schedule normal-priority task
    print("2. Scheduling normal-priority task...")
    task2_id = orchestrator.schedule_test(
        test_config={"task": "regular", "data": "normal"},
        priority=TestPriority.NORMAL
    )
    print(f"   Scheduled task: {task2_id}\n")

    # Example 3: Schedule urgent task
    print("3. Scheduling urgent task...")
    task3_id = orchestrator.schedule_test(
        test_config={"task": "critical", "data": "urgent"},
        priority=TestPriority.URGENT
    )
    print(f"   Scheduled task: {task3_id}\n")

    # Example 4: Schedule recurring task with cron
    print("4. Scheduling recurring task (every 5 minutes)...")
    task4_id = orchestrator.schedule_test(
        test_config={"task": "recurring", "data": "periodic"},
        priority=TestPriority.NORMAL,
        cron="*/5 * * * *"  # Every 5 minutes
    )
    print(f"   Scheduled recurring task: {task4_id}\n")

    # Example 5: Add task dependencies
    print("5. Creating task with dependency...")
    task5_id = orchestrator.schedule_test(
        test_config={"task": "dependent", "data": "requires-task1"},
        priority=TestPriority.NORMAL
    )
    orchestrator.add_dependency(task5_id, depends_on=task1_id)
    print(f"   Task {task5_id} depends on {task1_id}\n")

    # Example 6: Get queue status
    print("6. Queue status:")
    status = orchestrator.get_queue_status()
    print(json.dumps(status, indent=2))
    print()

    # Example 7: Start scheduler and execute tasks
    print("7. Starting scheduler...")
    orchestrator.start_scheduler()
    print("   Scheduler started. Executing tasks...\n")

    # Wait for tasks to execute
    print("8. Waiting for tasks to complete (10 seconds)...")
    time.sleep(10)

    # Example 8: Get individual task status
    print("\n9. Task statuses:")
    for task_id in [task1_id, task2_id, task3_id, task4_id, task5_id]:
        task_status = orchestrator.get_test_status(task_id)
        if task_status:
            print(f"   {task_id}: {task_status['status']} (priority: {task_status['priority']})")

    # Example 9: Get final queue status
    print("\n10. Final queue status:")
    final_status = orchestrator.get_queue_status()
    print(f"   Running: {final_status['running_tests']}")
    print(f"   Pending: {final_status['pending_tests']}")
    print(f"   Total executed: {final_status['stats']['total_executed']}")
    print(f"   Total completed: {final_status['stats']['total_completed']}")
    print(f"   Total failed: {final_status['stats']['total_failed']}")

    # Example 10: Save state
    print("\n11. Saving orchestrator state...")
    orchestrator.save_state()
    print("   State saved to disk\n")

    # Stop scheduler
    print("12. Stopping scheduler...")
    orchestrator.stop_scheduler()
    print("   Scheduler stopped\n")

    print("=== Examples completed ===")


if __name__ == "__main__":
    main()
