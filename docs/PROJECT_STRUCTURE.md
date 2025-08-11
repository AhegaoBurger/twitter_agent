# Project Structure

## Overview

This document describes the organization and structure of the posting bot project. The project follows Python packaging best practices with clear separation of concerns across different modules, including a **human-in-the-loop approval system** via Telegram.

## Directory Structure

```
posting/
├── src/                          # Main source code
│   ├── __init__.py
│   ├── main.py                   # Application entry point
│   ├── bot.py                    # Main bot orchestration with approval integration
│   │
│   ├── config/                   # Configuration management
│   │   ├── __init__.py           # Config package exports
│   │   └── settings.py           # Environment variables and settings (includes Telegram config)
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
│   │   ├── twitter_client.py     # Twitter API client (with improved error handling)
│   │   └── telegram_client.py    # Telegram bot for human approval workflow
│   │
│   ├── services/                 # Business logic services
│   │   ├── __init__.py
│   │   ├── content_generator.py  # Content creation logic
│   │   ├── hashtag_monitor.py    # Hashtag monitoring service
│   │   ├── news_monitor.py       # News feed monitoring
│   │   ├── timeline_monitor.py   # Timeline monitoring service
│   │   └── approval_service.py   # Human-in-the-loop approval coordination
│   │
│   └── utils/                    # Utility functions and helpers
│       ├── __init__.py           # Utils package exports
│       ├── helpers.py            # General utility functions
│       ├── hash_url.py           # URL hashing utilities
│       └── twitter_validation.py # Twitter-specific validation utilities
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
├── prompts/                      # LLM prompt templates
│   ├── cecil_dao_system_prompt.md # Main system prompt for the bot
│   ├── mention_reply_prompt.md   # Template for reply generation
│   ├── news_reaction_prompt.md   # Template for news-based posts
│   ├── scheduled_post_prompt.md  # Template for scheduled content
│   ├── poll_content_prompt.md    # Template for poll generation
│   ├── thread_post_prompt.md     # Template for thread creation
│   └── image_prompt_generation.md # Template for image prompt creation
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

- `settings.py`: Environment variables, API keys, database connections, **Telegram bot configuration**
- `__init__.py`: Package exports for backward compatibility
- Centralized configuration with environment variable loading
- Type hints and validation for configuration values
- **New Telegram-specific settings**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_APPROVED_USER_IDS`, approval timeouts

```python
# Usage
from config import DATABASE_URL, TWITTER_API_KEY, TELEGRAM_BOT_TOKEN
# or
from config.settings import HUMAN_APPROVAL_ENABLED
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
- `twitter_client.py`: Twitter API operations with **improved error handling, rate limiting, and connection resilience**
- `telegram_client.py`: **NEW** - Telegram bot for human approval workflow
- Handles authentication, rate limiting, and error handling

```python
# Usage
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient
from clients.telegram_client import TelegramApprovalClient
```

**New Telegram Client Features:**
- Singleton pattern to prevent multiple bot instances
- Async message handling with callback support
- Inline keyboards for approval/rejection/edit actions
- Automatic cleanup of expired approval requests
- Thread-safe operation with the main bot loop

### `src/services/`
**Business Logic Services**

- `content_generator.py`: Content creation and formatting logic
- `hashtag_monitor.py`: Hashtag search and engagement logic
- `news_monitor.py`: RSS feed monitoring and processing
- `timeline_monitor.py`: Following timeline monitoring
- `approval_service.py`: **NEW** - Coordinates human-in-the-loop approval workflow

```python
# Usage
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator
from services.approval_service import HumanApprovalService
```

**New Approval Service Features:**
- Manages the complete approval workflow
- Handles timeouts and fallback to auto-approval
- Supports feedback-based content regeneration
- Integrates with Telegram for user interaction
- Configurable approval timeouts and retry logic

**Architecture Pattern:**
- Each service is responsible for a specific business domain
- Services orchestrate between clients (database, Twitter, LLM, **Telegram**)
- Clean separation between business logic and external integrations

### `src/utils/`
**Utility Functions**

- `helpers.py`: General utility functions used across the application
- `hash_url.py`: URL hashing and content deduplication utilities
- `twitter_validation.py`: **NEW** - Twitter-specific text validation and length checking
- `__init__.py`: Package exports for common utilities

```python
# Usage
from utils import some_helper_function
from utils.hash_url import hash_content
from utils.twitter_validation import TwitterValidator
```

**New Twitter Validation Features:**
- Uses official Twitter text parsing rules
- Handles URL length calculation (23 chars for t.co)
- Smart truncation that preserves important tokens
- Poll option validation
- Thread preparation and validation

### `prompts/`
**LLM Prompt Templates**

- `cecil_dao_system_prompt.md`: Main system prompt defining the bot's personality and guidelines
- `mention_reply_prompt.md`: Template for generating replies to mentions
- `news_reaction_prompt.md`: Template for creating posts about news articles
- `scheduled_post_prompt.md`: Template for scheduled content
- `poll_content_prompt.md`: Template for generating poll questions and options
- `thread_post_prompt.md`: Template for creating multi-tweet threads
- `image_prompt_generation.md`: Template for generating image prompts

```python
# Usage
from utils.helpers import load_system_prompt, load_human_prompt
system_prompt = load_system_prompt()
reply_prompt = load_human_prompt("mention_reply_prompt.md", MENTION_TEXT=mention.text)
```

### `scripts/`
**Management and Utility Scripts**

- `migrate.py`: Database migration management with Alembic integration
- `db_tools.py`: Database inspection, maintenance, and debugging tools
- `README.md`: Comprehensive documentation for all scripts

```bash
# Usage examples
python scripts/migrate.py upgrade
python scripts/db_tools.py status
python scripts/db_tools.py inspect news_signals
```

## Human-in-the-Loop Approval System

### Overview
The bot now includes a sophisticated human approval system via Telegram that allows human reviewers to:
- **Approve** tweets for immediate posting
- **Reject** tweets to prevent posting
- **Request edits** with specific feedback for content regeneration

### Workflow
1. **Content Generation**: Bot generates tweet content using LLM
2. **Approval Request**: Content is sent to configured Telegram users
3. **Human Review**: Reviewers receive formatted messages with approval buttons
4. **Decision Processing**: Bot processes approval/rejection/feedback
5. **Content Posting**: Approved content is posted to Twitter
6. **Feedback Loop**: Rejected content with feedback is regenerated

### Configuration
```python
# Enable/disable human approval
HUMAN_APPROVAL_ENABLED = True

# Telegram bot configuration
TELEGRAM_BOT_TOKEN = "your_bot_token"
TELEGRAM_APPROVED_USER_IDS = [12345, 67890]  # Telegram user IDs

# Approval timeouts
APPROVAL_TIMEOUT_MINUTES = 30
APPROVAL_RETRY_ON_FEEDBACK = True
```

### Telegram Bot Features
- **Command Support**: `/start`, `/status`, `/help`
- **Inline Keyboards**: Quick approval/rejection buttons
- **Feedback System**: Text-based feedback for content improvement
- **Timeout Handling**: Automatic cleanup of expired requests
- **Multi-User Support**: Send approvals to multiple reviewers
- **Conflict Prevention**: Singleton pattern prevents multiple bot instances

## Import Patterns

### Recommended Import Styles

```python
# Database operations
from database import PostgresClient, db_session
from database.models import NewsSignal, PostedContent

# Configuration (including new Telegram settings)
from config import TWITTER_API_KEY, DATABASE_URL, HUMAN_APPROVAL_ENABLED

# Services (including new approval service)
from services.news_monitor import NewsMonitor
from services.content_generator import ContentGenerator
from services.approval_service import HumanApprovalService

# External clients (including new Telegram client)
from clients.twitter_client import TwitterClient
from clients.llm_client import LLMClient
from clients.telegram_client import TelegramApprovalClient

# Utilities (including new validation tools)
from utils.helpers import format_content
from utils.hash_url import generate_content_hash
from utils.twitter_validation import TwitterValidator
```

## Key Files

### Entry Points
- `main.py`: Application entry point, initializes and starts the bot
- `bot.py`: Main bot orchestration, coordinates all services **including approval workflow**

### Core Logic
- `services/`: Contains all business logic separated by domain
- `clients/`: External API integrations with proper error handling
- `database/client.py`: High-level database operations

### Configuration & Infrastructure
- `config/settings.py`: All environment variables and settings **including Telegram config**
- `database/connection.py`: Database connection management
- `alembic/`: Database migration management

### **New Approval System Components**
- `clients/telegram_client.py`: Telegram bot for human interaction
- `services/approval_service.py`: Approval workflow coordination
- `utils/twitter_validation.py`: Tweet validation and formatting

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
   - **Consider approval integration** for user-facing content

3. **External Integrations**:
   - Add new client in `src/clients/`
   - Handle authentication and error cases
   - Use from services layer

4. **Utility Functions**:
   - Add to `src/utils/helpers.py` for general functions
   - Create new module in `src/utils/` for specific domains

### **Setting Up Human Approval**

1. **Create Telegram Bot**:
   ```bash
   # Message @BotFather on Telegram
   /newbot
   # Follow prompts to get bot token
   ```

2. **Configure Environment**:
   ```bash
   HUMAN_APPROVAL_ENABLED=true
   TELEGRAM_BOT_TOKEN=your_bot_token_here
   TELEGRAM_APPROVED_USER_IDS=123456789,987654321
   APPROVAL_TIMEOUT_MINUTES=30
   ```

3. **Get User IDs**:
   - Start your bot
   - Send `/start` command
   - Bot will show your user ID if not authorized
   - Add authorized user IDs to config

4. **Test Approval Flow**:
   - Run the bot
   - Generate content that triggers approval
   - Check Telegram for approval messages
   - Test approve/reject/edit workflows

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
- **Services**: Business logic, orchestration, **approval workflow management**
- **Clients**: External API communication (**Twitter, LLM, Telegram**)
- **Database**: Data persistence and queries
- **Utils**: Reusable helper functions, **validation utilities**
- **Config**: Environment and settings management

### Error Handling
- **Clients handle external API errors with retry logic and timeouts**
- Services handle business logic errors
- Database layer handles connection and transaction errors
- Main application handles coordination errors
- **Approval service handles timeout and fallback scenarios**

### Configuration
- All environment variables in `config/settings.py`
- Type hints and validation
- Default values where appropriate
- Clear documentation of required vs optional settings
- **Separate approval system configuration section**

## Troubleshooting Common Issues

### **Rate Limiting and Timeouts**
The project now includes improved error handling for common issues:

1. **Twitter Rate Limits**:
   - Automatic backoff and retry with exponential delays
   - Minimum 3-second intervals between requests
   - Graceful handling of 429 (Too Many Requests) errors

2. **Connection Issues**:
   - Retry logic for dropped connections
   - Timeout handling for network requests
   - Fallback mechanisms for API failures

3. **Telegram Bot Conflicts**:
   - Singleton pattern prevents multiple bot instances
   - Proper cleanup on shutdown
   - Thread-safe operation

### **Approval System Issues**

1. **Bot Not Responding**:
   ```bash
   # Check if bot token is valid
   curl https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getMe

   # Verify user IDs are correct
   # Send /start to your bot to get your user ID
   ```

2. **Approval Timeouts**:
   - Default timeout reduced to 10 minutes for faster cycles
   - Auto-approval fallback if Telegram bot is unavailable
   - Configurable timeout settings

3. **Multiple Bot Instances**:
   - Only one bot instance should run at a time
   - Use `pkill -f "python.*main.py"` to stop existing instances
   - Check for other processes using the same bot token

### **Performance Optimization**

1. **Cycle Time Management**:
   - Reduced approval timeout to prevent long cycles
   - Non-blocking approval requests
   - Graceful timeout handling

2. **Memory Management**:
   - Automatic cleanup of expired approvals
   - Singleton pattern for Telegram client
   - Connection pooling for database

## Migration from Old Structure

If you're updating imports in existing code:

```python
# Old imports:
import config
from clients.db_client import PostgresClient
from models import NewsSignal
import utils

# New imports:
from config import DATABASE_URL, TWITTER_API_KEY, HUMAN_APPROVAL_ENABLED
from database import PostgresClient, NewsSignal
from utils.helpers import helper_function
from utils.twitter_validation import TwitterValidator
from services.approval_service import HumanApprovalService
from clients.telegram_client import TelegramApprovalClient
```

## Adding New Packages

When adding new functionality:

1. Create package directory with `__init__.py`
2. Define clear responsibility boundary
3. Add exports in `__init__.py`
4. Update this documentation
5. Consider dependencies and import cycles
6. **Consider approval integration for user-facing features**

## Security Considerations

### **Telegram Bot Security**
- Store bot token securely (environment variables)
- Limit approved user IDs to trusted reviewers
- Validate all user inputs and commands
- Use HTTPS for webhook mode (if implemented)
- Regular token rotation recommended

### **API Keys and Tokens**
- Never commit API keys to version control
- Use environment variables or secure key management
- Rotate keys regularly
- Monitor API usage for anomalies

### **Database Security**
- Use connection pooling with limits
- Validate all inputs to prevent SQL injection
- Regular backup and security updates
- Monitor for unusual query patterns

## Monitoring and Logging

### **Approval System Monitoring**
```python
# Key metrics to monitor:
- Approval response times
- Approval/rejection rates
- Timeout frequency
- Bot uptime and availability
- User interaction patterns
```

### **Performance Metrics**
```python
# Bot performance indicators:
- Cycle completion times
- API error rates
- Database query performance
- Memory usage trends
- Network connectivity issues
```

## Future Considerations

- **Enhanced Approval UI**: Web-based approval interface
- **Multi-channel Approval**: Discord, Slack integration
- **Advanced Analytics**: Approval patterns, content performance
- **A/B Testing**: Content variant testing with approval
- **Automated Moderation**: AI-powered pre-screening
- **Audit Logging**: Detailed approval decision tracking
- **Role-based Permissions**: Different approval levels
- **Scheduled Approvals**: Batch approval for scheduled content

## API Documentation

### **Approval Service API**
```python
# Request approval for single tweet
status, feedback = approval_service.request_approval(
    content="Tweet content",
    post_type="news_triggered",
    source_url="https://example.com",
    image_url="https://image.url"
)

# Request approval for thread
status, feedback = approval_service.request_thread_approval(
    tweets=["Tweet 1", "Tweet 2", "Tweet 3"],
    post_type="weekly_thread"
)

# Request approval for poll
status, feedback = approval_service.request_poll_approval(
    poll_data={"question": "Question?", "options": ["A", "B", "C"]},
    post_type="weekly_poll"
)
```

### **Telegram Client API**
```python
# Send approval request
approval_id = telegram_client.request_approval(
    content="Content to approve",
    post_type="news_triggered",
    metadata={"source_url": "https://example.com"},
    callback=approval_callback_function
)

# Check approval status
is_expired = telegram_client.check_approval_timeout(approval_id)

# Cleanup expired approvals
telegram_client.cleanup_expired_approvals()
```

This enhanced project structure now includes comprehensive documentation for the human-in-the-loop approval system, improved error handling, and better operational practices for running a production Twitter bot with human oversight.
