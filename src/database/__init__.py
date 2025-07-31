# src/database/__init__.py
"""
Database package - SQLAlchemy models, connections, and utilities.

This package provides a clean interface for database operations using SQLAlchemy.
"""

from .connection import (
    DatabaseManager,
    db_manager,
    get_db_session,
    db_session,
    init_db,
    test_db_connection,
    close_db
)

from .models import (
    Base,
    NewsSignal,
    PostedContent,
    ProcessedMention,
    FollowedTimelineLog,
    ProactiveEngagementLog
)

from .client import PostgresClient

__all__ = [
    # Connection management
    'DatabaseManager',
    'db_manager',
    'get_db_session',
    'db_session',
    'init_db',
    'test_db_connection',
    'close_db',

    # Models
    'Base',
    'NewsSignal',
    'PostedContent',
    'ProcessedMention',
    'FollowedTimelineLog',
    'ProactiveEngagementLog',

    # Client
    'PostgresClient',
]
