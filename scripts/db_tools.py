#!/usr/bin/env python3
"""
Database Tools Script

Provides common database management operations for the posting bot.

Usage:
    python scripts/db_tools.py status              # Show database status
    python scripts/db_tools.py test                # Test database connection
    python scripts/db_tools.py reset               # Reset all tables (DANGEROUS)
    python scripts/db_tools.py clean               # Clean old/test data
    python scripts/db_tools.py inspect <table>     # Inspect table contents
    python scripts/db_tools.py counts              # Show record counts
    python scripts/db_tools.py schema              # Show schema information
"""

import sys
import os
import argparse
from pathlib import Path
from datetime import datetime, timedelta


# Change to project root and add src to path
script_dir = Path(__file__).parent
project_root = script_dir.parent
os.chdir(project_root)
sys.path.insert(0, str(project_root / "src"))

try:
    from database import (
        db_manager, db_session, test_db_connection, init_db,
        NewsSignal, PostedContent, ProcessedMention,
        FollowedTimelineLog, ProactiveEngagementLog, Base
    )
    from sqlalchemy import inspect
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running this from the project root directory")
    sys.exit(1)


def test_connection():
    """Test database connection."""
    print("🔍 Testing Database Connection")
    print("=" * 50)

    try:
        success = test_db_connection()
        if success:
            print("✅ Database connection successful!")

            # Show basic connection info
            engine = db_manager.engine
            print(f"📊 Database URL: {str(engine.url).replace(engine.url.password or '', '***')}")
            print(f"🔧 Dialect: {engine.dialect.name}")
            print(f"🚀 Driver: {engine.dialect.driver}")
            print(f"🏊 Pool size: {engine.pool.size()}")
            return True
        else:
            print("❌ Database connection failed!")
            return False
    except Exception as e:
        print(f"❌ Connection error: {e}")
        return False


def show_status():
    """Show comprehensive database status."""
    print("📋 Database Status Report")
    print("=" * 50)

    # Test connection
    if not test_connection():
        return False

    print("\n🗄️  Table Information:")

    try:
        with db_session() as session:
            # Get table info
            inspector = inspect(db_manager.engine)
            table_names = inspector.get_table_names()

            for table_name in sorted(table_names):
                columns = inspector.get_columns(table_name)
                indexes = inspector.get_indexes(table_name)

                print(f"\n📋 {table_name}")
                print(f"   Columns: {len(columns)}")
                print(f"   Indexes: {len(indexes)}")

                # Show record count if it's one of our main tables
                model_map = {
                    'news_signals': NewsSignal,
                    'posted_content': PostedContent,
                    'processed_mentions': ProcessedMention,
                    'followed_timeline_log': FollowedTimelineLog,
                    'proactive_engagement_log': ProactiveEngagementLog
                }

                if table_name in model_map:
                    count = session.query(model_map[table_name]).count()
                    print(f"   Records: {count:,}")

        return True

    except Exception as e:
        print(f"❌ Error getting status: {e}")
        return False


def show_counts():
    """Show record counts for all tables."""
    print("📊 Record Counts")
    print("=" * 50)

    try:
        with db_session() as session:
            tables = [
                (NewsSignal, "News Signals"),
                (PostedContent, "Posted Content"),
                (ProcessedMention, "Processed Mentions"),
                (FollowedTimelineLog, "Timeline Log"),
                (ProactiveEngagementLog, "Engagement Log")
            ]

            total_records = 0
            for model, display_name in tables:
                count = session.query(model).count()
                total_records += count
                print(f"📋 {display_name:<20}: {count:>8,} records")

            print("-" * 40)
            print(f"📊 Total Records: {total_records:>13,}")

        return True

    except Exception as e:
        print(f"❌ Error getting counts: {e}")
        return False


def inspect_table(table_name):
    """Inspect contents of a specific table."""
    print(f"🔍 Inspecting Table: {table_name}")
    print("=" * 50)

    model_map = {
        'news_signals': NewsSignal,
        'posted_content': PostedContent,
        'processed_mentions': ProcessedMention,
        'followed_timeline_log': FollowedTimelineLog,
        'proactive_engagement_log': ProactiveEngagementLog
    }

    if table_name not in model_map:
        print(f"❌ Unknown table: {table_name}")
        print(f"Available tables: {', '.join(model_map.keys())}")
        return False

    try:
        model = model_map[table_name]

        with db_session() as session:
            # Get basic stats
            total_count = session.query(model).count()
            print(f"📊 Total records: {total_count:,}")

            if total_count == 0:
                print("📭 Table is empty")
                return True

            # Show recent records
            recent_records = session.query(model).limit(5).all()

            print(f"\n📋 Recent Records (showing {len(recent_records)}):")
            print("-" * 70)

            for i, record in enumerate(recent_records, 1):
                print(f"{i}. {record}")

            # Show column information
            print("\n🏗️  Schema Information:")
            inspector = inspect(db_manager.engine)
            columns = inspector.get_columns(table_name)

            for col in columns:
                nullable = "NULL" if col.get('nullable', True) else "NOT NULL"
                default = " DEFAULT {}".format(col.get('default', '')) if col.get('default') else ""
                print(f"   {col['name']:<25} {col['type']:<20} {nullable}{default}")

        return True

    except Exception as e:
        print(f"❌ Error inspecting table: {e}")
        return False


def show_schema():
    """Show database schema information."""
    print("🏗️  Database Schema")
    print("=" * 50)

    try:
        inspector = inspect(db_manager.engine)
        table_names = inspector.get_table_names()

        for table_name in sorted(table_names):
            print(f"\n📋 Table: {table_name}")
            print("-" * 40)

            # Columns
            columns = inspector.get_columns(table_name)
            for col in columns:
                nullable = "NULL" if col.get('nullable', True) else "NOT NULL"
                pk = " [PK]" if col.get('primary_key', False) else ""
                print(f"  {col['name']:<25} {col['type']:<20} {nullable}{pk}")

            # Indexes
            indexes = inspector.get_indexes(table_name)
            if indexes:
                print("  Indexes:")
                for idx in indexes:
                    unique = " [UNIQUE]" if idx.get('unique', False) else ""
                    columns_str = ", ".join(idx['column_names'])
                    print(f"    {idx['name']}: ({columns_str}){unique}")

        return True

    except Exception as e:
        print(f"❌ Error showing schema: {e}")
        return False


def clean_old_data(days=30):
    """Clean old data from the database."""
    print(f"🧹 Cleaning data older than {days} days")
    print("=" * 50)

    cutoff_date = datetime.now() - timedelta(days=days)

    try:
        with db_session() as session:
            # Clean old processed news signals
            old_signals = session.query(NewsSignal).filter(
                NewsSignal.created_at < cutoff_date,
                NewsSignal.processed == True
            )
            signal_count = old_signals.count()

            if signal_count > 0:
                old_signals.delete()
                print(f"🗑️  Deleted {signal_count} old processed news signals")
            else:
                print("📭 No old news signals to clean")

            # Clean old timeline logs (keep engagement records)
            old_timeline = session.query(FollowedTimelineLog).filter(
                FollowedTimelineLog.checked_at < cutoff_date,
                FollowedTimelineLog.was_engaged == False
            )
            timeline_count = old_timeline.count()

            if timeline_count > 0:
                old_timeline.delete()
                print(f"🗑️  Deleted {timeline_count} old timeline log entries")
            else:
                print("📭 No old timeline entries to clean")

            print("✅ Cleanup completed successfully")
            return True

    except Exception as e:
        print(f"❌ Error during cleanup: {e}")
        return False


def reset_database():
    """Reset all database tables (DANGEROUS!)."""
    print("⚠️  DATABASE RESET - THIS WILL DELETE ALL DATA!")
    print("=" * 50)

    confirmation = input("Type 'DELETE ALL DATA' to confirm: ")
    if confirmation != 'DELETE ALL DATA':
        print("❌ Reset cancelled")
        return False

    try:
        print("🗑️  Dropping all tables...")
        Base.metadata.drop_all(bind=db_manager.engine)
        print("✅ All tables dropped")

        print("🏗️  Creating fresh tables...")
        init_db()
        print("✅ Fresh tables created")

        print("🎉 Database reset completed successfully")
        return True

    except Exception as e:
        print(f"❌ Error during reset: {e}")
        return False


def main():
    """Main CLI interface."""
    parser = argparse.ArgumentParser(
        description='Database management tools for posting bot',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/db_tools.py status                    # Full database status
  python scripts/db_tools.py test                      # Test connection only
  python scripts/db_tools.py counts                    # Show record counts
  python scripts/db_tools.py inspect news_signals     # Inspect specific table
  python scripts/db_tools.py clean --days 7           # Clean data older than 7 days
  python scripts/db_tools.py schema                    # Show database schema
        """
    )

    parser.add_argument('command',
                       choices=['status', 'test', 'reset', 'clean', 'inspect', 'counts', 'schema'],
                       help='Command to execute')
    parser.add_argument('table', nargs='?',
                       help='Table name (for inspect command)')
    parser.add_argument('--days', type=int, default=30,
                       help='Number of days for clean command (default: 30)')

    args = parser.parse_args()

    # Execute the requested command
    success = False

    if args.command == 'status':
        success = show_status()
    elif args.command == 'test':
        success = test_connection()
    elif args.command == 'counts':
        success = show_counts()
    elif args.command == 'schema':
        success = show_schema()
    elif args.command == 'inspect':
        if not args.table:
            print("❌ Table name required for inspect command")
            parser.print_help()
            sys.exit(1)
        success = inspect_table(args.table)
    elif args.command == 'clean':
        success = clean_old_data(args.days)
    elif args.command == 'reset':
        success = reset_database()

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
