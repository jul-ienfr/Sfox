"""
Card Checker constants - single source of truth for statuses and modes.
"""

# Statuses that count as a successful test outcome
SUCCESS_STATUSES = frozenset({"success", "pass", "preflight_ok"})

# Valid execution modes
VALID_EXECUTION_MODES = frozenset({"simulation", "real", "preflight", "dry_run"})


def is_success(status: str) -> bool:
    """Check if a test status represents a successful outcome."""
    return status in SUCCESS_STATUSES
