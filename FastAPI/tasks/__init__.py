# =============================================================================
# Memory Management Container - Tasks Package
# =============================================================================

"""
Celery tasks package for Memory Management Container

This package contains all background tasks for:
- System monitoring and health checks
- Search operations and memory retrieval
"""

__version__ = "1.0.0"
__author__ = "Memory Management Team"

# Import task modules
from . import monitoring_tasks
from . import search_tasks

__all__ = [
    'monitoring_tasks',
    'search_tasks'
] 