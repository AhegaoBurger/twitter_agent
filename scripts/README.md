# Scripts Directory

This directory contains utility scripts for managing and maintaining the posting bot application.

## Available Scripts

### `migrate.py` - Database Migration Management

Manages database schema changes using Alembic migrations.

**Usage:**
```bash
# Show migration status
python scripts/migrate.py status

# Run all pending migrations
python scripts/migrate.py upgrade

# Create new migration after model changes
python scripts/migrate.py auto "add new feature"

# Show migration history
python scripts/migrate.py history

# Show current database revision
python scripts/migrate.py current

# Downgrade to specific revision
python scripts/migrate.py downgrade <revision_id>

# Create empty migration template
python scripts/migrate.py revision "custom changes"
```

**Examples:**
```bash
# Check what migrations need to be applied
python scripts/migrate.py status

# Apply all pending migrations to production
python scripts/migrate.py upgrade

# Create migration after adding new table
python scripts/migrate.py auto "add user preferences table"
```

### `db_tools.py` - Database Management Tools

Provides comprehensive database inspection, maintenance, and debugging tools.

**Usage:**
```bash
# Show complete database status
python scripts/db_tools.py status

# Test database connection
python scripts/db_tools.py test

# Show record counts for all tables
python scripts/db_tools.py counts

# Inspect specific table contents
python scripts/db_tools.py inspect <table_name>

# Show database schema
python scripts/db_tools.py schema

# Clean old data (default: 30 days)
python scripts/db_tools.py clean

# Clean data older than 7 days
python scripts/db_tools.py clean --days 7

# Reset all tables (DANGEROUS!)
python scripts/db_tools.py reset
```

**Examples:**
```bash
# Quick health check
python scripts/db_tools.py test

# See how much data you have
python scripts/db_tools.py counts

# Look at recent news signals
python scripts/db_tools.py inspect news_signals

# Clean up old processed data
python scripts/db_tools.py clean --days 14

# Get complete database overview
python scripts/db_tools.py status
```

**Available Tables for Inspection:**
- `news_signals` - News feed monitoring data
- `posted_content` - All posted tweets and content
- `processed_mentions` - Handled mentions and replies
- `followed_timeline_log` - Timeline monitoring logs
- `proactive_engagement_log` - Hashtag engagement tracking

## Prerequisites

Before running any scripts, ensure:

1. **Environment Setup**: All environment variables are configured
2. **Database Access**: Database is running and accessible
3. **Dependencies**: All Python packages are installed (`uv sync`)
4. **Working Directory**: Run from project root (`posting/`)

## Common Workflows

### Initial Setup
```bash
# Test database connection
python scripts/db_tools.py test

# Run initial migrations
python scripts/migrate.py upgrade

# Verify setup
python scripts/db_tools.py status
```

### Development Workflow
```bash
# After modifying database models
python scripts/migrate.py auto "describe your changes"

# Review the generated migration
# Edit alembic/versions/<timestamp>_*.py if needed

# Apply the migration
python scripts/migrate.py upgrade

# Verify changes
python scripts/db_tools.py schema
```

### Production Deployment
```bash
# Check migration status
python scripts/migrate.py status

# Backup database first!
# pg_dump your_database > backup.sql

# Apply migrations
python scripts/migrate.py upgrade

# Verify deployment
python scripts/db_tools.py test
```

### Maintenance Tasks
```bash
# Check database health
python scripts/db_tools.py status

# Monitor data growth
python scripts/db_tools.py counts

# Clean old data monthly
python scripts/db_tools.py clean --days 30

# Inspect specific issues
python scripts/db_tools.py inspect news_signals
```

### Debugging Issues
```bash
# Test basic connectivity
python scripts/db_tools.py test

# Check data integrity
python scripts/db_tools.py counts

# Examine recent records
python scripts/db_tools.py inspect <problematic_table>

# View schema for model mismatches
python scripts/db_tools.py schema
```

## Script Design Principles

### Path Independence
- All scripts automatically set the correct working directory
- Can be run from anywhere in the project
- Handle Python path setup automatically

### Error Handling
- Clear error messages with context
- Graceful degradation when possible
- Proper exit codes for automation

### Safety Features
- Confirmation prompts for destructive operations
- Dry-run modes where applicable
- Detailed logging of operations

### Consistent Interface
- Similar command-line patterns
- Consistent output formatting
- Help text and examples

## Environment Variables

Scripts use the same configuration as the main application:

```bash
# Database connection
DBNAME=your_database
USER=your_username  
PASSWORD=your_password
HOST=localhost
PORT=5432

# Or use connection URL
DB_URL=postgresql://user:pass@host:port/dbname
USE_DB_URL=true
```

## Troubleshooting

### "Import Error" Messages
- Ensure you're running from the project root directory
- Check that all dependencies are installed: `uv sync`
- Verify Python path includes the src directory

### "Connection Refused" Errors
- Check database server is running
- Verify connection parameters in environment
- Test manual connection: `psql -h host -U user -d database`

### "Permission Denied" Errors
- Check database user permissions
- Ensure user can create/modify tables for migrations
- Verify file system permissions for script execution

### "Migration Conflicts"
- Check for uncommitted model changes
- Review migration files in `alembic/versions/`
- Consider using `python scripts/migrate.py history` to trace issues

## Integration with Development Tools

### IDE Integration
Most IDEs can run these scripts directly:
- **VSCode**: Use integrated terminal
- **PyCharm**: Configure as external tools
- **Vim/Emacs**: Run in terminal splits

### CI/CD Integration
```yaml
# Example GitHub Actions step
- name: Run Database Migrations  
  run: python scripts/migrate.py upgrade

- name: Verify Database Health
  run: python scripts/db_tools.py test
```

### Monitoring Integration
```bash
# Health check endpoint
python scripts/db_tools.py test && echo "DB_OK" || echo "DB_ERROR"

# Metrics collection
python scripts/db_tools.py counts | grep "Total Records"
```

## Adding New Scripts

When adding new utility scripts:

1. **Follow naming convention**: `snake_case.py`
2. **Include comprehensive help**: Use argparse with examples
3. **Handle paths properly**: Set working directory and Python path
4. **Add error handling**: Clear messages and proper exit codes
5. **Update this README**: Document new functionality
6. **Test thoroughly**: Verify in different environments

## Security Considerations

- **Never commit credentials** in script files
- **Use environment variables** for sensitive configuration
- **Validate inputs** especially for destructive operations
- **Log operations** for audit trails
- **Restrict permissions** on production systems

## Performance Notes

- **Database operations** may take time with large datasets
- **Migration scripts** should be tested on staging first
- **Cleanup operations** can be resource-intensive
- **Index operations** may require maintenance windows