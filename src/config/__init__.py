# src/config/__init__.py
"""
Configuration package for the posting bot.

This package handles all configuration settings including database connections,
API keys, and application settings.
"""

from .settings import *

# Expose all settings at package level for backward compatibility
# This allows imports like: from config import DATABASE_URL
# instead of: from config.settings import DATABASE_URL
