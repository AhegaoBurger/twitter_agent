# Database Management with SQLAlchemy + Alembic

## Overview

This project uses **SQLAlchemy** as the ORM (Object-Relational Mapping) layer and **Alembic** for database migrations. This is the industry-standard approach for Python applications.

### Key Benefits

- **Type Safety**: SQLAlchemy models provide type hints and validation
- **Migration Management**: Alembic handles schema changes automatically
- **Connection Pooling**: Efficient database connection management
- **Query Builder**: Powerful and readable database queries
- **Cross-Database**: Works with PostgreSQL, MySQL, SQLite, etc.

## Architecture

```
├── src/
│   ├── models.py           # SQLAlchemy model definitions
│   ├── database.py         # Database configuration and session management
│   └── clients/
│       └── db_client.py    # High-level database operations
├── alembic/                # Migration files and configuration
│   ├── versions/           # Individual migration files
│   └── env.py             # Alembic environment configuration
├── alembic.ini            # Alembic configuration
├── migrate.py             # Migration management script
└── test_db.py             # Database testing script
```

## Database Models

### Core Tables

#### `NewsSignal`
Stores news signals for processing and posting.
```python
class NewsSignal(Base):
    id = Column(Integer, primary_key=True)
    source = Column(String)
    title = Column(Text)
    url = Column(Text)
    content_hash = Column(String, unique=True)
    relevance_score = Column(Integer)
    processed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.current_timestamp())
```

#### `PostedContent`
Tracks all content posted to avoid duplicates.
```python
class PostedContent(Base):
    id = Column(Integer, primary_key=True)
    content_hash = Column(String, unique=True)
    post_type = Column(String)
    tweet_id = Column(BigInteger)
    content = Column(Text)
    source_url = Column(Text)
    image_url = Column(Text)
    posted_at = Column(DateTime, default=func.current_timestamp())
```

#### `ProcessedMention`
Tracks processed mentions and replies.
```python
class ProcessedMention(Base):
    id = Column(Integer, primary_key=True)
    mention_tweet_id = Column(BigInteger, unique=True)
    conversation_tweet_id = Column(BigInteger)
    reply_tweet_id = Column(BigInteger)
    processed_at = Column(DateTime, default=func.current_timestamp())
    reply_content = Column(Text)
```

#### `FollowedTimelineLog`
Tracks tweets seen from followed accounts.
```python
class FollowedTimelineLog(Base):
    id = Column(Integer, primary_key=True)
    tweet_id = Column(BigInteger, nullable=False, unique=True)
    author_id = Column(BigInteger, nullable=False)
    checked_at = Column(DateTime(timezone=True), default=func.now())
    was_engaged = Column(Boolean, default=False)
```

#### `ProactiveEngagementLog`
Logs proactive engagements via hashtag searches.
```python
class ProactiveEngagementLog(Base):
    id = Column(Integer, primary_key=True)
    tweet_id = Column(BigInteger, nullable=False, unique=True)
    search_query = Column(Text, nullable=False)
    processed_at = Column(DateTime(timezone=True), default=func.now())
```

## Usage

### Basic Database Operations

```python
from clients.db_client import PostgresClient

# Initialize client (automatically creates tables)
client = PostgresClient()

# Check if content exists
is_posted = client.is_content_hash_posted("some_hash")

# Log new content
client.log_posted_tweet(
    content_hash="unique_hash",
    post_type="news",
    tweet_id="1234567890",
    content="Tweet content here",
    source_url="https://example.com"
)

# Get unprocessed signals
signal = client.get_unprocessed_signal()
if signal:
    print(f"Processing: {signal['title']}")
    client.mark_signal_as_processed(signal['id'])
```

### Direct SQLAlchemy Usage

```python
from database import db_session
from models import NewsSignal

# Using context manager (recommended)
with db_session() as session:
    signals = session.query(NewsSignal).filter(
        NewsSignal.processed == False
    ).order_by(NewsSignal.relevance_score.desc()).all()
    
    for signal in signals:
        print(f"Signal: {signal.title}")
        signal.processed = True
    # Automatically commits and closes session
```

## Migration Management

### Using the Migration Script

```bash
# Show current migration status
python migrate.py status

# Run all pending migrations
python migrate.py upgrade

# Create a new migration after model changes
python migrate.py auto "add user preferences table"

# Show migration history
python migrate.py history

# Show current database revision
python migrate.py current

# Downgrade to specific revision
python migrate.py downgrade <revision_id>
```

### Direct Alembic Commands

```bash
# Generate migration from model changes
alembic revision --autogenerate -m "add new column"

# Apply all migrations
alembic upgrade head

# Show current revision
alembic current

# Show migration history
alembic history --verbose
```

## Common Workflows

### Adding a New Table

1. **Define the model** in `src/models.py`:
```python
class UserPreference(Base):
    __tablename__ = 'user_preferences'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(BigInteger, nullable=False)
    setting_name = Column(String(100), nullable=False)
    setting_value = Column(Text)
    created_at = Column(DateTime, default=func.current_timestamp())
```

2. **Generate migration**:
```bash
python migrate.py auto "add user preferences table"
```

3. **Review the generated migration** in `alembic/versions/`

4. **Apply the migration**:
```bash
python migrate.py upgrade
```

### Adding a Column

1. **Modify the model** in `src/models.py`:
```python
class PostedContent(Base):
    # ... existing columns ...
    engagement_count = Column(Integer, default=0)  # New column
```

2. **Generate and apply migration**:
```bash
python migrate.py auto "add engagement count to posted content"
python migrate.py upgrade
```

### Database Schema Changes

For complex changes, you might need to create manual migrations:

```bash
python migrate.py revision "custom migration description"
```

Then edit the generated file to add custom SQL:

```python
def upgrade():
    # Add custom SQL here
    op.execute("CREATE INDEX CONCURRENTLY idx_custom ON table_name(column_name)")

def downgrade():
    # Add rollback SQL here
    op.execute("DROP INDEX IF EXISTS idx_custom")
```

## Environment Setup

### Dependencies

The project uses these key dependencies:
- `sqlalchemy>=2.0.0` - Modern SQLAlchemy ORM
- `alembic>=1.13.0` - Database migration management
- `psycopg2-binary>=2.9.9` - PostgreSQL adapter

### Configuration

Database connection is configured through environment variables:

```bash
# Using individual parameters
DBNAME=your_database
USER=your_username
PASSWORD=your_password
HOST=localhost
PORT=5432
USE_DB_URL=false

# Or using a full URL
DB_URL=postgresql://user:pass@localhost:5432/dbname
USE_DB_URL=true
```

## Testing

### Test Database Connection

```bash
python test_db.py
```

This script tests:
- ✅ Database connection
- ✅ Table creation
- ✅ Basic queries
- ✅ Client operations
- ✅ Write operations

### Manual Testing

```python
# Test basic connection
from database import test_db_connection
success = test_db_connection()
print(f"Connection: {'✅' if success else '❌'}")

# Test table creation
from database import init_db
init_db()
print("✅ Tables initialized")
```

## Production Considerations

### Migration Strategy

1. **Always backup** before running migrations in production
2. **Test migrations** on a staging environment first
3. **Run migrations during maintenance windows** for large changes
4. **Monitor migration performance** for large tables

### Connection Pooling

The database manager uses connection pooling:
- Pool size: 10 connections
- Max overflow: 20 additional connections
- Pool recycle: 3600 seconds (1 hour)
- Connection validation enabled

### Performance Tips

1. **Use database sessions efficiently**:
```python
# Good: Use context manager
with db_session() as session:
    # Do multiple operations
    pass

# Avoid: Creating multiple sessions
session1 = get_db_session()
session2 = get_db_session()  # Wasteful
```

2. **Batch operations** when possible:
```python
with db_session() as session:
    # Batch insert
    signals = [NewsSignal(...) for _ in range(100)]
    session.add_all(signals)
```

3. **Use appropriate indexes** for common queries

## Troubleshooting

### Common Issues

#### "No module named 'config'"
Make sure you're running scripts from the posting directory:
```bash
cd posting
python test_db.py
```

#### "Connection refused"
Check your database configuration:
- Is PostgreSQL running?
- Are connection parameters correct?
- Can you connect manually: `psql -h localhost -U username -d dbname`

#### "Table already exists"
This usually means:
- Migration was partially applied
- Manual table creation conflicts
- Check with: `python migrate.py current`

#### "Migration fails"
1. Check the migration file for syntax errors
2. Verify database permissions
3. Look at the full error message
4. Consider rolling back: `python migrate.py downgrade <previous_revision>`

### Recovery Procedures

#### Reset migrations (development only)
```sql
-- Connect to your database
DROP TABLE alembic_version;
-- Drop other tables if needed
```

Then re-run:
```bash
python migrate.py upgrade
```

#### Fix broken migration
1. Identify the problematic migration
2. Fix the migration file
3. Reset to previous version: `python migrate.py downgrade <prev_rev>`
4. Re-run: `python migrate.py upgrade`

## Best Practices

### Model Design
- Use descriptive table and column names
- Add appropriate constraints and indexes
- Include created_at/updated_at timestamps
- Use proper data types (BigInteger for Tweet IDs)

### Migration Management
- Always review auto-generated migrations
- Write descriptive migration messages
- Test migrations on development data first
- Keep migrations small and focused

### Database Operations
- Use transactions for related operations
- Handle exceptions appropriately
- Close sessions properly (use context managers)
- Log database operations for debugging

## Resources

- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)