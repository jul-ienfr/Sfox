"""
Root conftest for addon-card-checker.

Prevents pytest from treating this directory as a package
and trying to load __init__.py with relative imports.
"""

import sys
from pathlib import Path

# Add this directory to sys.path so modules can be imported directly
_addon_dir = Path(__file__).parent
if str(_addon_dir) not in sys.path:
    sys.path.insert(0, str(_addon_dir))

# Tell pytest to only collect from the tests/ subdirectory
collect_ignore_glob = ["__init__.py", "api/*.py", "automation/*.py",
                       "enterprise/*.py", "recording/*.py", "integrations/*.py"]
