#!/usr/bin/env python3
"""
Database Migration Management Script using Alembic

This script provides a command-line interface for managing database migrations.

Usage:
    python migrate.py upgrade           # Run all pending migrations
    python migrate.py downgrade <rev>   # Downgrade to specific revision
    python migrate.py current           # Show current revision
    python migrate.py history           # Show migration history
    python migrate.py revision <msg>    # Create new migration
    python migrate.py auto <msg>        # Auto-generate migration from model changes
    python migrate.py status            # Show migration status
"""

import sys
import os
import argparse
import subprocess
from pathlib import Path

def run_alembic_command(command: list):
    """Run an alembic command and handle errors."""
    try:
        result = subprocess.run(
            ["alembic"] + command,
            capture_output=True,
            text=True,
            check=True
        )
        print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: alembic {' '.join(command)}", file=sys.stderr)
        print(e.stdout)
        print(e.stderr, file=sys.stderr)
        return False
    except FileNotFoundError:
        print("❌ Alembic not found. Make sure it's installed: pip install alembic", file=sys.stderr)
        return False

def upgrade(target="head"):
    """Run database migrations."""
    print(f"🚀 Running migrations to {target}...")
    return run_alembic_command(["upgrade", target])

def downgrade(target):
    """Downgrade database to specific revision."""
    if not target:
        print("❌ Target revision required for downgrade")
        return False

    print(f"⬇️  Downgrading database to {target}...")
    return run_alembic_command(["downgrade", target])

def current():
    """Show current database revision."""
    print("📍 Current database revision:")
    return run_alembic_command(["current"])

def history():
    """Show migration history."""
    print("📜 Migration history:")
    return run_alembic_command(["history"])

def revision(message):
    """Create a new empty migration."""
    if not message:
        print("❌ Migration message required")
        return False

    print(f"📝 Creating new migration: {message}")
    return run_alembic_command(["revision", "-m", message])

def auto_revision(message):
    """Auto-generate migration from model changes."""
    if not message:
        print("❌ Migration message required")
        return False

    print(f"🔍 Auto-generating migration: {message}")
    return run_alembic_command(["revision", "--autogenerate", "-m", message])

def status():
    """Show migration status."""
    print("📋 Migration Status")
    print("=" * 50)

    # Show current revision
    print("\n🎯 Current Revision:")
    run_alembic_command(["current"])

    # Show history with verbose output
    print("\n📜 Recent Migrations:")
    run_alembic_command(["history", "--verbose"])

    return True

def init_alembic():
    """Initialize Alembic in the current directory."""
    print("🔧 Initializing Alembic...")
    return run_alembic_command(["init", "alembic"])

def check_alembic_setup():
    """Check if Alembic is properly set up."""
    alembic_ini = Path("alembic.ini")
    alembic_dir = Path("alembic")

    if not alembic_ini.exists():
        print("❌ alembic.ini not found. Run 'python migrate.py init' first.")
        return False

    if not alembic_dir.exists():
        print("❌ alembic directory not found. Run 'python migrate.py init' first.")
        return False

    return True

def main():
    parser = argparse.ArgumentParser(
        description='Database Migration Management with Alembic',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python migrate.py upgrade          # Run all pending migrations
  python migrate.py auto "add users" # Auto-generate migration for model changes
  python migrate.py current          # Show current database revision
  python migrate.py status           # Show detailed migration status
        """
    )

    parser.add_argument('command',
                       choices=['upgrade', 'downgrade', 'current', 'history',
                               'revision', 'auto', 'status', 'init'],
                       help='Migration command to execute')
    parser.add_argument('target', nargs='?',
                       help='Target revision (for downgrade) or message (for revision/auto)')

    args = parser.parse_args()

    # Change to the project root directory (parent of scripts/)
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    os.chdir(project_root)

    # Special case for init command
    if args.command == 'init':
        success = init_alembic()
        sys.exit(0 if success else 1)

    # Check if Alembic is set up (except for init command)
    if not check_alembic_setup():
        sys.exit(1)

    # Execute the requested command
    success = False

    if args.command == 'upgrade':
        target = args.target or "head"
        success = upgrade(target)
    elif args.command == 'downgrade':
        success = downgrade(args.target)
    elif args.command == 'current':
        success = current()
    elif args.command == 'history':
        success = history()
    elif args.command == 'revision':
        success = revision(args.target)
    elif args.command == 'auto':
        success = auto_revision(args.target)
    elif args.command == 'status':
        success = status()

    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
