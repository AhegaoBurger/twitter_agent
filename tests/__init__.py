# tests/__init__.py
"""
Test package for the posting bot.

This package contains all test modules for the posting bot application,
including database tests, client tests, and integration tests.
"""

import sys
import os
from pathlib import Path

# Add src directory to Python path for all test modules
_project_root = Path(__file__).parent.parent
_src_path = _project_root / "src"
if str(_src_path) not in sys.path:
    sys.path.insert(0, str(_src_path))

# Common test utilities and fixtures can be added here
# For example:
# - Database test fixtures
# - Mock objects
# - Test data generators
# - Common assertion helpers

__all__ = [
    # Export common test utilities here when added
]
