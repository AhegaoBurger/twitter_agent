# Project Structure

## Overview

This document describes the organization and structure of the posting bot project. The project follows Python packaging best practices with clear separation of concerns across different modules.

## Directory Structure

```
posting/
├── src/                          # Main source code
│   ├── __init__.py
│   ├── main.py                   # Application entry point
│   ├── bot.py                    # Main bot orchestration
│   │
│   ├── config/                   # Configuration management
│   │   ├── __init__.py           # Config package exports
│   │   └── settings.py           # Environment variables and settings
│   │
│   ├── database/                 # Database layer (SQLAlchemy + Alembic)
│   │   ├── __init__.py           # Database package exports
│   │   ├── models.py             # SQLAlchemy model definitions
│   │   ├── connection.py         # Database connection management
│   │   └── client.py             # High-level database operations
│   │
│   ├── clients/                  # External service clients
│   │   ├── __init__.py
│   │   ├── llm_client.py         # OpenAI/LLM API client
│   │   └── twitter_client.py     # Twitter API client
│   │
│   ├── services/                 # Business logic services
│   │   ├── __init__.py
│   │   ├── content_generator.py  # Content creation logic
│   │   ├── hashtag_monitor.py    # Hashtag monitoring service
│   │   ├── news_monitor.py       # News feed monitoring
│   │   └── timeline_monitor.py   # Timeline monitoring service
│   │
│   └── utils/                    # Utility functions and helpers
│       ├── __init__.py           # Utils package exports
│       ├── helpers.py            # General utility functions
│       └── hash_url.py           # URL hashing utilities
│
├── scripts/                      # Management and utility scripts
│   ├── README.md                 # Scripts documentation
│   ├── migrate.py                # Database migration management
│   └── db_tools.py               # Database inspection and maintenance
│
├── tests/                        # Test modules and utilities
│   ├── __init__.py               # Test package setup
│   └── test_db.py                # Database connectivity and functionality tests
│
├── docs/                         # Documentation
│   ├── DATABASE.md               # Database setup and migration guide
│   └── PROJECT_STRUCTURE.md      # This file
│
├── alembic/                      # Database migration files
│   ├── versions/                 # Individual migration files
│   ├── env.py                    # Alembic environment configuration
│   └── README
│
├── alembic.ini                   # Alembic configuration
├── pyproject.toml                # Project dependencies and configuration
└── README.md                     # Project overview
```

## Package Descriptions

### `src/config/`
**Configuration Management**

- `settings.py`: Environment variables, API keys, database connections
- `__init__.py`: Package exports for backward compatibility
- Centralized configuration with environment variable loading
- Type hints and validation for configuration values

```python
# Usage
from config import DATABASE_URL, TWITTER_API_KEY
# or
from config.settings import DATABASE_URL
```

### `src/database/`
**Database Layer (SQLAlchemy + Alembic)**

- `models.py`: SQLAlchemy model definitions for all database tables
- `connection.py`: Database engine, session management, connection pooling
- `client.py`: High-level database operations (PostgresClient class)
- `__init__.py`: Unified package exports for clean importing

```python
# Usage examples
from database import PostgresClient, NewsSignal, db_session
from database.models import PostedContent
from database.connection import init_db
```

**Key Features:**
- SQLAlchemy 2.0+ with modern syntax
- Connection pooling and automatic reconnection
- Context managers for session management
- Type-safe database operations

### `src/clients/`
**External Service Clients**

- `llm_client.py`: OpenAI and other LLM API integrations
- `twitter_client.py`: Twitter API operations (posts, mentions, searches)
- Handles authentication, rate limiting, and error handling

```python
# Usage
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient
```

### `src/services/`
**Business Logic Services**

- `content_generator.py`: Content creation and formatting logic
- `hashtag_monitor.py`: Hashtag search and engagement logic
- `news_monitor.py`: RSS feed monitoring and processing
- `timeline_monitor.py`: Following timeline monitoring

```python
# Usage
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator
```

**Architecture Pattern:**
- Each service is responsible for a specific business domain
- Services orchestrate between clients (database, Twitter, LLM)
- Clean separation between business logic and external integrations

### `src/utils/`
**Utility Functions**

- `helpers.py`: General utility functions used across the application
- `hash_url.py`: URL hashing and content deduplication utilities
- `__init__.py`: Package exports for common utilities
- Common functions that don't belong to specific domains

```python
# Usage
from utils import some_helper_function
from utils.hash_url import hash_content
```

### `scripts/`
**Management and Utility Scripts**

- `migrate.py`: Database migration management with Alembic integration
- `db_tools.py`: Database inspection, maintenance, and debugging tools
- `README.md`: Comprehensive documentation for all scripts
- Scripts are designed to be run from any location in the project

```bash
# Usage examples
python scripts/migrate.py upgrade
python scripts/db_tools.py status
python scripts/db_tools.py inspect news_signals
```

### `tests/`
**Test Modules**

- `test_db.py`: Database connectivity and functionality tests
- `__init__.py`: Test package setup with automatic path configuration
- Comprehensive test suite for database operations and integrations

```bash
# Usage
python tests/test_db.py
```

## Import Patterns

### Recommended Import Styles

```python
# Database operations
from database import PostgresClient, db_session
from database.models import NewsSignal, PostedContent

# Configuration
from config import TWITTER_API_KEY, DATABASE_URL

# Services
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator

# External clients
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient

# Utilities
from utils.helpers import format_content
from utils.hash_url import generate_content_hash
```

### Package-Level Exports

Each package (`database`, `config`, `utils`) exposes its main functionality through `__init__.py` files, allowing for clean imports:

```python
# Instead of:
from database.connection import db_session
from database.models import NewsSignal
from database.client import PostgresClient

# You can use:
from database import db_session, NewsSignal, PostgresClient
```

## Key Files

### Entry Points
- `main.py`: Application entry point, initializes and starts the bot
- `bot.py`: Main bot orchestration, coordinates all services

### Core Logic
- `services/`: Contains all business logic separated by domain
- `clients/`: External API integrations with proper error handling
- `database/client.py`: High-level database operations

### Configuration & Infrastructure
- `config/settings.py`: All environment variables and settings
- `database/connection.py`: Database connection management
- `alembic/`: Database migration management

## Development Workflow

### Adding New Features

1. **Database Changes**: 
   - Update models in `src/database/models.py`
   - Generate migration: `python scripts/migrate.py auto "description"`
   - Apply migration: `python scripts/migrate.py upgrade`

2. **New Service Logic**:
   - Create new service in `src/services/`
   - Import and use existing clients
   - Add to main bot orchestration in `src/bot.py`

3. **External Integrations**:
   - Add new client in `src/clients/`
   - Handle authentication and error cases
   - Use from services layer

4. **Utility Functions**:
   - Add to `src/utils/helpers.py` for general functions
   - Create new module in `src/utils/` for specific domains

### Testing and Management

```bash
# Test database connectivity and functionality
python tests/test_db.py

# Database management and inspection
python scripts/db_tools.py status
python scripts/db_tools.py test
python scripts/db_tools.py inspect <table_name>

# Migration management
python scripts/migrate.py status
python scripts/migrate.py upgrade
python scripts/migrate.py auto "new feature"

# Database maintenance
python scripts/db_tools.py clean --days 30
python scripts/db_tools.py counts
```

## Best Practices

### Import Organization
1. Standard library imports
2. Third-party imports  
3. Local application imports
4. Relative imports (avoid when possible)

### Module Responsibilities
- **Services**: Business logic, orchestration
- **Clients**: External API communication
- **Database**: Data persistence and queries
- **Utils**: Reusable helper functions
- **Config**: Environment and settings management

### Error Handling
- Clients handle external API errors
- Services handle business logic errors
- Database layer handles connection and transaction errors
- Main application handles coordination errors

### Configuration
- All environment variables in `config/settings.py`
- Type hints and validation
- Default values where appropriate
- Clear documentation of required vs optional settings

## Migration from Old Structure

If you're updating imports in existing code:

```python
# Old imports:
import config
from clients.db_client import PostgresClient
from models import NewsSignal
import utils

# New imports:
from config import DATABASE_URL, TWITTER_API_KEY  # or specific variables
from database import PostgresClient, NewsSignal
from utils.helpers import helper_function
```

## Adding New Packages

When adding new functionality:

1. Create package directory with `__init__.py`
2. Define clear responsibility boundary
3. Add exports in `__init__.py`
4. Update this documentation
5. Consider dependencies and import cycles

## Future Considerations

- **tests/**: Expand comprehensive test suite (unit, integration, e2e)
- **monitoring/**: Add logging, metrics, health checks
- **api/**: If adding REST API endpoints
- **tasks/**: For background job management
- **deployment/**: Docker, CI/CD configurations