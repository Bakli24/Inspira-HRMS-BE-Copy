#!/usr/bin/env python3
"""
Roster Data Truncation Script
Safely truncates all roster-related data from the database
"""

import asyncio
import os
import sys
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.models.roster import RosterEntry, RosterProcessingLog, RosterSubmission

settings = get_settings()


async def truncate_roster_data(confirm: bool = False):
    """Truncate all roster-related data"""

    if not confirm:
        print("⚠️  WARNING: This will DELETE ALL roster data from the database!")
        print("   - All roster submissions")
        print("   - All roster entries (employee shift assignments)")
        print("   - All roster processing logs")
        print("")
        print("This action CANNOT be undone!")
        print("")
        response = input(
            "Are you sure you want to continue? Type 'DELETE ALL ROSTER DATA' to confirm: "
        )

        if response != "DELETE ALL ROSTER DATA":
            print("❌ Operation cancelled")
            return False

    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with AsyncSessionLocal() as session:
        print("🔍 Checking current roster data...")

        # Count existing data
        submissions_count = await session.scalar(select(func.count(RosterSubmission.id)))
        entries_count = await session.scalar(select(func.count(RosterEntry.id)))
        logs_count = await session.scalar(select(func.count(RosterProcessingLog.id)))

        print(f"📊 Current data:")
        print(f"   - Roster Submissions: {submissions_count}")
        print(f"   - Roster Entries: {entries_count}")
        print(f"   - Processing Logs: {logs_count}")
        print("")

        if submissions_count == 0 and entries_count == 0 and logs_count == 0:
            print("✅ No roster data found. Nothing to truncate.")
            return True

        print("🗑️  Starting data truncation...")

        try:
            # Truncate in order (respecting foreign key constraints)
            print("   🔸 Truncating roster processing logs...")
            await session.execute(text("TRUNCATE TABLE roster_processing_logs CASCADE"))

            print("   🔸 Truncating roster entries...")
            await session.execute(text("TRUNCATE TABLE roster_entries CASCADE"))

            print("   🔸 Truncating roster submissions...")
            await session.execute(text("TRUNCATE TABLE roster_submissions CASCADE"))

            # Reset sequences
            print("   🔸 Resetting sequences...")
            await session.execute(text("ALTER SEQUENCE roster_submissions_id_seq RESTART WITH 1"))
            await session.execute(text("ALTER SEQUENCE roster_entries_id_seq RESTART WITH 1"))
            await session.execute(
                text("ALTER SEQUENCE roster_processing_logs_id_seq RESTART WITH 1")
            )

            # Commit transaction
            await session.commit()

            print("✅ All roster data has been successfully truncated!")

            # Verify truncation
            print("🔍 Verifying truncation...")
            submissions_count = await session.scalar(select(func.count(RosterSubmission.id)))
            entries_count = await session.scalar(select(func.count(RosterEntry.id)))
            logs_count = await session.scalar(select(func.count(RosterProcessingLog.id)))

            print(f"📊 After truncation:")
            print(f"   - Roster Submissions: {submissions_count}")
            print(f"   - Roster Entries: {entries_count}")
            print(f"   - Processing Logs: {logs_count}")

            if submissions_count == 0 and entries_count == 0 and logs_count == 0:
                print("✅ Truncation verified successfully!")
                return True
            else:
                print("⚠️  Warning: Some data may still remain")
                return False

        except Exception as e:
            await session.rollback()
            print(f"❌ Error during truncation: {str(e)}")
            return False


async def backup_roster_data():
    """Create a backup of roster data before truncation"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = f"roster_backup_{timestamp}.sql"

    print(f"💾 Creating backup: {backup_file}")

    # Use pg_dump to create backup
    import subprocess

    try:
        # Extract connection details from URL
        db_url = settings.database_url
        # postgresql://username:password@host:port/database
        if "://" in db_url:
            _, connection_part = db_url.split("://", 1)
            if "@" in connection_part:
                auth_part, host_part = connection_part.split("@", 1)
                username, password = (
                    auth_part.split(":", 1) if ":" in auth_part else (auth_part, "")
                )
                if "/" in host_part:
                    host_port, database = host_part.split("/", 1)
                    host, port = (
                        host_port.split(":", 1) if ":" in host_port else (host_port, "5432")
                    )
                else:
                    host, port, database = host_part, "5432", ""
            else:
                host_part = connection_part
                username, password = "", ""
                if "/" in host_part:
                    host_port, database = host_part.split("/", 1)
                    host, port = (
                        host_port.split(":", 1) if ":" in host_port else (host_port, "5432")
                    )
                else:
                    host, port, database = host_part, "5432", ""

        # Create pg_dump command for roster tables only
        cmd = [
            "pg_dump",
            "-h",
            host,
            "-p",
            port,
            "-U",
            username,
            "-d",
            database,
            "--data-only",
            "--table=roster_submissions",
            "--table=roster_entries",
            "--table=roster_processing_logs",
            "-f",
            backup_file,
        ]

        # Set password environment variable
        env = os.environ.copy()
        if password:
            env["PGPASSWORD"] = password

        result = subprocess.run(cmd, capture_output=True, text=True, env=env)

        if result.returncode == 0:
            print(f"✅ Backup created successfully: {backup_file}")
            return backup_file
        else:
            print(f"⚠️  Backup failed: {result.stderr}")
            return None

    except Exception as e:
        print(f"⚠️  Could not create backup: {str(e)}")
        return None


async def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(description="Truncate roster data")
    parser.add_argument("--confirm", action="store_true", help="Skip confirmation prompt")
    parser.add_argument("--backup", action="store_true", help="Create backup before truncation")
    parser.add_argument(
        "--backup-only", action="store_true", help="Only create backup, don't truncate"
    )

    args = parser.parse_args()

    if args.backup_only:
        await backup_roster_data()
        return

    if args.backup:
        backup_file = await backup_roster_data()
        if backup_file:
            print(f"💾 Backup completed: {backup_file}")
        print("")

    success = await truncate_roster_data(args.confirm)

    if success:
        print("")
        print("🎉 Roster data truncation completed successfully!")
        print("📁 You can now upload your new roster file.")
        print("")
        print("💡 Next steps:")
        print("   1. Upload your new roster file through the admin portal")
        print("   2. Or use the API endpoint: POST /api/v1/roster/submit")
        print("   3. Verify the data in the admin portal: /admin/rosters")
    else:
        print("")
        print("❌ Roster data truncation failed!")
        print("Please check the error messages above and try again.")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("🗑️  Roster Data Truncation Script")
        print("=" * 40)
        print("\nThis script will remove ALL roster data from the database.")
        print("\nUsage:")
        print("  python truncate_roster_data.py                    # Interactive mode")
        print("  python truncate_roster_data.py --confirm          # Skip confirmation")
        print("  python truncate_roster_data.py --backup           # Create backup first")
        print("  python truncate_roster_data.py --backup-only      # Only create backup")
        print("\nWarning: This action cannot be undone!")
        print()
    else:
        asyncio.run(main())
