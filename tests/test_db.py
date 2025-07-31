#!/usr/bin/env python3
"""
Database Connection Test Script

Tests the SQLAlchemy database connection and basic operations.
"""

import sys

from pathlib import Path

# Add src directory to path (from tests/ directory, go up to project root then to src/)
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

try:
    from database import db_manager, db_session, test_db_connection, init_db
    from database import NewsSignal, PostedContent, ProcessedMention, FollowedTimelineLog, ProactiveEngagementLog
    from database import PostgresClient
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running this from the posting/tests directory or project root")
    sys.exit(1)

def test_basic_connection():
    """Test basic database connection."""
    print("🔍 Testing database connection...")

    try:
        success = test_db_connection()
        if success:
            print("✅ Database connection successful!")
            return True
        else:
            print("❌ Database connection failed!")
            return False
    except Exception as e:
        print(f"❌ Database connection error: {e}")
        return False

def test_table_creation():
    """Test table creation."""
    print("\n🏗️  Testing table creation...")

    try:
        init_db()
        print("✅ Tables created/verified successfully!")
        return True
    except Exception as e:
        print(f"❌ Table creation failed: {e}")
        return False

def test_basic_queries():
    """Test basic database queries."""
    print("\n📊 Testing basic queries...")

    try:
        with db_session() as session:
            # Test counting records in each table
            tables = [
                (NewsSignal, "news_signals"),
                (PostedContent, "posted_content"),
                (ProcessedMention, "processed_mentions"),
                (FollowedTimelineLog, "followed_timeline_log"),
                (ProactiveEngagementLog, "proactive_engagement_log")
            ]

            for model, table_name in tables:
                count = session.query(model).count()
                print(f"  📋 {table_name}: {count} records")

        print("✅ Basic queries successful!")
        return True
    except Exception as e:
        print(f"❌ Query test failed: {e}")
        return False

def test_client_operations():
    """Test PostgresClient operations."""
    print("\n🤖 Testing PostgresClient operations...")

    try:
        client = PostgresClient()

        # Test simple read operations
        last_mention = client.get_last_processed_mention_id()
        print(f"  📝 Last processed mention ID: {last_mention}")

        processed = client.is_mention_processed("12345")
        print(f"  🔍 Test mention processed: {processed}")

        hash_posted = client.is_content_hash_posted("test_hash")
        print(f"  🔍 Test hash posted: {hash_posted}")

        signal_processed = client.is_signal_processed("test_signal_hash")
        print(f"  🔍 Test signal processed: {signal_processed}")

        unprocessed_signal = client.get_unprocessed_signal()
        print(f"  📰 Unprocessed signals available: {bool(unprocessed_signal)}")

        engagements_today = client.get_proactive_engagements_today()
        print(f"  🎯 Proactive engagements today: {engagements_today}")

        print("✅ PostgresClient operations successful!")
        return True
    except Exception as e:
        print(f"❌ PostgresClient test failed: {e}")
        return False

def test_write_operations():
    """Test basic write operations (non-destructive)."""
    print("\n✏️  Testing write operations...")

    try:
        from datetime import datetime

        with db_session() as session:
            # Test creating a test news signal
            test_signal = NewsSignal(
                source="test_source",
                title="Test Signal",
                url="https://test.com",
                content_hash="test_write_hash_123",
                relevance_score=5,
                processed=False,
                created_at=datetime.utcnow()
            )
            session.add(test_signal)
            session.flush()  # Get the ID without committing

            signal_id = test_signal.id
            print(f"  📝 Created test signal with ID: {signal_id}")

            # Test querying it back
            retrieved = session.query(NewsSignal).filter(
                NewsSignal.content_hash == "test_write_hash_123"
            ).first()

            if retrieved:
                print(f"  ✅ Successfully retrieved test signal: {retrieved.title}")
            else:
                print("  ❌ Failed to retrieve test signal")
                return False

            # Clean up - rollback the transaction
            session.rollback()
            print("  🧹 Test data cleaned up (transaction rolled back)")

        print("✅ Write operations test successful!")
        return True
    except Exception as e:
        print(f"❌ Write operations test failed: {e}")
        return False

def show_database_info():
    """Show database information."""
    print("\n📋 Database Information")
    print("=" * 50)

    try:
        engine = db_manager.engine
        print(f"Database URL: {engine.url}")
        print(f"Dialect: {engine.dialect.name}")
        print(f"Driver: {engine.dialect.driver}")

        # Show table names
        inspector = engine.dialect.get_table_names(engine.connect())
        print("Tables: {}".format(', '.join(inspector) if inspector else 'None found'))

    except Exception as e:
        print(f"Could not retrieve database info: {e}")

def main():
    """Run all database tests."""
    print("🧪 Database Connection Test Suite")
    print("=" * 50)

    tests = [
        ("Basic Connection", test_basic_connection),
        ("Table Creation", test_table_creation),
        ("Basic Queries", test_basic_queries),
        ("Client Operations", test_client_operations),
        ("Write Operations", test_write_operations),
    ]

    passed = 0
    total = len(tests)

    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"❌ {test_name} failed")
        except Exception as e:
            print(f"❌ {test_name} crashed: {e}")

    # Show database info
    show_database_info()

    # Summary
    print("\n📊 Test Summary")
    print("=" * 50)
    print(f"Passed: {passed}/{total}")
    print(f"Success Rate: {(passed/total)*100:.1f}%")

    if passed == total:
        print("🎉 All tests passed! Database is working correctly.")
        sys.exit(0)
    else:
        print("⚠️  Some tests failed. Check the output above for details.")
        sys.exit(1)

if __name__ == "__main__":
    main()
