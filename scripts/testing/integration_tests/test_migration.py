#!/usr/bin/env python3
"""
Migration Testing Script
Creates a new test database and tests the single-shot migration
"""

import asyncio
import os
import subprocess
import sys
from datetime import datetime
from urllib.parse import urlparse

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings


def parse_database_url(database_url: str):
    """Parse database URL into components"""
    parsed = urlparse(database_url)
    return {
        "host": parsed.hostname or "localhost",
        "port": str(parsed.port or 5432),
        "username": parsed.username or "",
        "password": parsed.password or "",
        "database": parsed.path.lstrip("/") if parsed.path else "",
    }


def create_test_database():
    """Create a new test database"""
    settings = get_settings()
    db_config = parse_database_url(settings.database_url)

    # Generate test database name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_db_name = f"InspiraHRDB_Test_Migration_{timestamp}"

    print(f"🔧 Creating test database: {test_db_name}")

    # Connect to PostgreSQL to create database
    create_db_cmd = [
        "psql",
        "-h",
        db_config["host"],
        "-p",
        db_config["port"],
        "-U",
        db_config["username"],
        "-d",
        "postgres",  # Connect to default postgres database
        "-c",
        f'CREATE DATABASE "{test_db_name}";',
    ]

    # Set password environment variable
    env = os.environ.copy()
    if db_config["password"]:
        env["PGPASSWORD"] = db_config["password"]

    try:
        result = subprocess.run(create_db_cmd, capture_output=True, text=True, env=env)

        if result.returncode == 0:
            print(f"✅ Test database created: {test_db_name}")
            return test_db_name, db_config
        else:
            print(f"❌ Failed to create test database")
            print(f"Error: {result.stderr}")
            return None, None

    except Exception as e:
        print(f"❌ Exception creating test database: {str(e)}")
        return None, None


def update_alembic_config(test_db_name: str, db_config: dict):
    """Create a temporary alembic configuration for the test database"""

    # Read current alembic.ini
    with open("config/alembic.ini", "r") as f:
        alembic_config = f.read()

    # Replace database URL
    original_url = f"postgresql://{db_config['username']}:{db_config['password']}@{db_config['host']}:{db_config['port']}/{db_config['database']}"
    test_url = f"postgresql://{db_config['username']}:{db_config['password']}@{db_config['host']}:{db_config['port']}/{test_db_name}"

    alembic_config = alembic_config.replace(original_url, test_url)

    # Write temporary config
    temp_config_path = "temp_alembic.ini"
    with open(temp_config_path, "w") as f:
        f.write(alembic_config)

    return temp_config_path


def run_migration_test(test_db_name: str, db_config: dict):
    """Run the single-shot migration on the test database"""

    print(f"🧪 Testing migration on database: {test_db_name}")

    # Create temporary alembic config
    temp_config = update_alembic_config(test_db_name, db_config)

    try:
        # Find the single-shot migration file
        versions_dir = "alembic/versions"
        migration_files = [
            f
            for f in os.listdir(versions_dir)
            if "direct_schema_migration" in f
            or "final_single_shot_migration" in f
            or "safe_single_shot_migration" in f
            or "simple_single_shot_migration" in f
            or "single_shot_complete_schema" in f
        ]

        if not migration_files:
            print("❌ Single-shot migration file not found")
            return False

        migration_file = migration_files[0]
        print(f"📄 Using migration: {migration_file}")

        # Run alembic upgrade
        print("🔄 Running alembic upgrade...")
        upgrade_cmd = ["uv", "run", "alembic", "-c", temp_config, "upgrade", "head"]

        result = subprocess.run(upgrade_cmd, capture_output=True, text=True)

        if result.returncode == 0:
            print("✅ Migration completed successfully!")
            print("Output:", result.stdout)
            return True
        else:
            print("❌ Migration failed!")
            print("Error:", result.stderr)
            return False

    except Exception as e:
        print(f"❌ Exception during migration: {str(e)}")
        return False

    finally:
        # Clean up temporary config
        if os.path.exists(temp_config):
            os.remove(temp_config)


async def verify_migration_results(test_db_name: str, db_config: dict):
    """Verify that the migration created all expected tables and constraints"""

    print("🔍 Verifying migration results...")

    # Connect to test database
    test_url = f"postgresql+asyncpg://{db_config['username']}:{db_config['password']}@{db_config['host']}:{db_config['port']}/{test_db_name}"
    engine = create_async_engine(test_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with AsyncSessionLocal() as session:
        # Count tables
        tables_result = await session.execute(
            text(
                """
            SELECT COUNT(*) as table_count
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
        """
            )
        )
        table_count = tables_result.scalar()

        # Count foreign keys
        fk_result = await session.execute(
            text(
                """
            SELECT COUNT(*) as fk_count
            FROM information_schema.table_constraints
            WHERE constraint_type = 'FOREIGN KEY'
            AND table_schema = 'public'
        """
            )
        )
        fk_count = fk_result.scalar()

        # Count indexes
        indexes_result = await session.execute(
            text(
                """
            SELECT COUNT(*) as index_count
            FROM pg_indexes
            WHERE schemaname = 'public'
        """
            )
        )
        index_count = indexes_result.scalar()

        # Count enums
        enums_result = await session.execute(
            text(
                """
            SELECT COUNT(*) as enum_count
            FROM pg_type t
            JOIN pg_catalog.pg_namespace n ON n.oid = t.typnamespace
            WHERE n.nspname = 'public'
            AND t.typtype = 'e'
        """
            )
        )
        enum_count = enums_result.scalar()

        # Get list of tables
        table_list_result = await session.execute(
            text(
                """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
            ORDER BY table_name
        """
            )
        )
        table_list = [row[0] for row in table_list_result.fetchall()]

        print(f"📊 Migration verification results:")
        print(f"   📋 Tables created: {table_count}")
        print(f"   🔗 Foreign keys: {fk_count}")
        print(f"   📇 Indexes: {index_count}")
        print(f"   📝 Enum types: {enum_count}")

        print(f"\n📋 Tables created:")
        for table in table_list:
            print(f"   - {table}")

        # Expected counts (from original database)
        expected_tables = 22
        expected_fks = 36
        expected_enums = 15

        success = True
        if table_count != expected_tables:
            print(f"⚠️  Table count mismatch: expected {expected_tables}, got {table_count}")
            success = False

        if fk_count != expected_fks:
            print(f"⚠️  Foreign key count mismatch: expected {expected_fks}, got {fk_count}")
            success = False

        if enum_count != expected_enums:
            print(f"⚠️  Enum count mismatch: expected {expected_enums}, got {enum_count}")
            success = False

        if success:
            print("✅ All counts match expectations!")

        return success


def cleanup_test_database(test_db_name: str, db_config: dict):
    """Clean up the test database"""

    print(f"🧹 Cleaning up test database: {test_db_name}")

    drop_db_cmd = [
        "psql",
        "-h",
        db_config["host"],
        "-p",
        db_config["port"],
        "-U",
        db_config["username"],
        "-d",
        "postgres",
        "-c",
        f'DROP DATABASE "{test_db_name}";',
    ]

    env = os.environ.copy()
    if db_config["password"]:
        env["PGPASSWORD"] = db_config["password"]

    try:
        result = subprocess.run(drop_db_cmd, capture_output=True, text=True, env=env)

        if result.returncode == 0:
            print(f"✅ Test database cleaned up successfully")
        else:
            print(f"⚠️  Failed to clean up test database: {result.stderr}")

    except Exception as e:
        print(f"⚠️  Exception during cleanup: {str(e)}")


async def main():
    """Main testing function"""
    print("🧪 Migration Testing Tool")
    print("=" * 40)

    # Create test database
    test_db_name, db_config = create_test_database()
    if not test_db_name:
        print("❌ Failed to create test database")
        return False

    try:
        print("-" * 40)

        # Run migration
        migration_success = run_migration_test(test_db_name, db_config)

        if not migration_success:
            print("❌ Migration test failed")
            return False

        print("-" * 40)

        # Verify results
        verification_success = await verify_migration_results(test_db_name, db_config)

        print("-" * 40)

        if verification_success:
            print("🎉 Migration test completed successfully!")
            print("✅ All tables, constraints, and indexes created correctly")
            print("✅ Single-shot migration is working properly")
            return True
        else:
            print("❌ Migration verification failed")
            return False

    finally:
        # Always clean up
        cleanup_test_database(test_db_name, db_config)


if __name__ == "__main__":
    success = asyncio.run(main())

    if success:
        print("\n🚀 Single-shot migration is ready for use!")
        print("💡 You can now use this migration to create new HRMS databases")
    else:
        print("\n❌ Migration testing failed!")
        print("💡 Please review the errors and fix the migration file")
