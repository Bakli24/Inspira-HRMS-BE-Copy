#!/usr/bin/env python3
"""
Database Backup Script
Creates comprehensive backups of the HRMS database
"""

import os
import subprocess
import sys
from datetime import datetime
from urllib.parse import urlparse

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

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


def create_database_backup(backup_type="full"):
    """Create database backup"""
    settings = get_settings()
    db_config = parse_database_url(settings.database_url)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Ensure backup directory exists
    backup_dir = os.path.join("data", "backups")
    os.makedirs(backup_dir, exist_ok=True)

    if backup_type == "full":
        # Full database backup (schema + data)
        backup_file = os.path.join(backup_dir, f"full_backup_{timestamp}.sql")
        cmd = [
            "pg_dump",
            "-h",
            db_config["host"],
            "-p",
            db_config["port"],
            "-U",
            db_config["username"],
            "-d",
            db_config["database"],
            "--verbose",
            "--clean",
            "--if-exists",
            "--create",
            "-f",
            backup_file,
        ]
    elif backup_type == "schema":
        # Schema only backup
        backup_file = os.path.join(backup_dir, f"schema_backup_{timestamp}.sql")
        cmd = [
            "pg_dump",
            "-h",
            db_config["host"],
            "-p",
            db_config["port"],
            "-U",
            db_config["username"],
            "-d",
            db_config["database"],
            "--schema-only",
            "--verbose",
            "--clean",
            "--if-exists",
            "-f",
            backup_file,
        ]
    elif backup_type == "data":
        # Data only backup
        backup_file = os.path.join(backup_dir, f"data_backup_{timestamp}.sql")
        cmd = [
            "pg_dump",
            "-h",
            db_config["host"],
            "-p",
            db_config["port"],
            "-U",
            db_config["username"],
            "-d",
            db_config["database"],
            "--data-only",
            "--verbose",
            "-f",
            backup_file,
        ]

    # Set password environment variable
    env = os.environ.copy()
    if db_config["password"]:
        env["PGPASSWORD"] = db_config["password"]

    print(f"🔄 Creating {backup_type} backup...")
    print(f"📁 Database: {db_config['database']}")
    print(f"🏠 Host: {db_config['host']}:{db_config['port']}")
    print(f"👤 User: {db_config['username']}")
    print(f"💾 Output: {backup_file}")
    print()

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, env=env)

        if result.returncode == 0:
            # Check if file was created and has content
            if os.path.exists(backup_file) and os.path.getsize(backup_file) > 0:
                file_size = os.path.getsize(backup_file)
                print(f"✅ Backup created successfully!")
                print(f"📄 File: {backup_file}")
                print(f"📏 Size: {file_size:,} bytes")
                return backup_file
            else:
                print(f"❌ Backup file is empty or not created")
                return None
        else:
            print(f"❌ Backup failed!")
            print(f"Error: {result.stderr}")
            return None

    except Exception as e:
        print(f"❌ Exception during backup: {str(e)}")
        return None


def create_table_structure_backup():
    """Create a detailed table structure backup"""
    import asyncio

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import sessionmaker

    async def get_table_info():
        settings = get_settings()
        async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
        engine = create_async_engine(async_db_url)
        AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with AsyncSessionLocal() as session:
            # Get all tables
            tables_result = await session.execute(
                text(
                    """
                SELECT table_name, table_type
                FROM information_schema.tables
                WHERE table_schema = 'public'
                ORDER BY table_name
            """
                )
            )

            tables = tables_result.fetchall()

            # Get detailed column information
            columns_result = await session.execute(
                text(
                    """
                SELECT
                    table_name,
                    column_name,
                    data_type,
                    is_nullable,
                    column_default,
                    character_maximum_length
                FROM information_schema.columns
                WHERE table_schema = 'public'
                ORDER BY table_name, ordinal_position
            """
                )
            )

            columns = columns_result.fetchall()

            # Get foreign key constraints
            fk_result = await session.execute(
                text(
                    """
                SELECT
                    tc.constraint_name,
                    tc.table_name,
                    kcu.column_name,
                    ccu.table_name AS foreign_table_name,
                    ccu.column_name AS foreign_column_name
                FROM information_schema.table_constraints AS tc
                JOIN information_schema.key_column_usage AS kcu
                    ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage AS ccu
                    ON ccu.constraint_name = tc.constraint_name
                WHERE tc.constraint_type = 'FOREIGN KEY'
                ORDER BY tc.table_name, tc.constraint_name
            """
                )
            )

            foreign_keys = fk_result.fetchall()

            # Get indexes
            indexes_result = await session.execute(
                text(
                    """
                SELECT
                    schemaname,
                    tablename,
                    indexname,
                    indexdef
                FROM pg_indexes
                WHERE schemaname = 'public'
                ORDER BY tablename, indexname
            """
                )
            )

            indexes = indexes_result.fetchall()

            return tables, columns, foreign_keys, indexes

    # Run async function
    tables, columns, foreign_keys, indexes = asyncio.run(get_table_info())

    # Create structure report
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    structure_file = os.path.join("data", "backups", f"db_structure_{timestamp}.md")

    with open(structure_file, "w") as f:
        f.write(f"# Database Structure Report\n")
        f.write(f"Generated: {datetime.now().isoformat()}\n\n")

        f.write(f"## Tables ({len(tables)} total)\n\n")
        for table in tables:
            f.write(f"- **{table.table_name}** ({table.table_type})\n")

        f.write(f"\n## Table Details\n\n")
        current_table = None
        for col in columns:
            if col.table_name != current_table:
                current_table = col.table_name
                f.write(f"\n### {current_table}\n\n")
                f.write("| Column | Type | Nullable | Default | Max Length |\n")
                f.write("|--------|------|----------|---------|------------|\n")

            max_len = col.character_maximum_length or "N/A"
            default = col.column_default or "None"
            f.write(
                f"| {col.column_name} | {col.data_type} | {col.is_nullable} | {default} | {max_len} |\n"
            )

        f.write(f"\n## Foreign Key Constraints ({len(foreign_keys)} total)\n\n")
        for fk in foreign_keys:
            f.write(
                f"- **{fk.table_name}.{fk.column_name}** → **{fk.foreign_table_name}.{fk.foreign_column_name}**\n"
            )

        f.write(f"\n## Indexes ({len(indexes)} total)\n\n")
        for idx in indexes:
            f.write(f"- **{idx.tablename}.{idx.indexname}**\n")
            f.write(f"  ```sql\n  {idx.indexdef}\n  ```\n\n")

    print(f"📊 Database structure report created: {structure_file}")
    return structure_file


def main():
    """Main backup function"""
    print("💾 HRMS Database Backup Tool")
    print("=" * 40)

    # Create all types of backups
    backups_created = []

    # Full backup
    full_backup = create_database_backup("full")
    if full_backup:
        backups_created.append(("Full Backup", full_backup))

    print("-" * 40)

    # Schema backup
    schema_backup = create_database_backup("schema")
    if schema_backup:
        backups_created.append(("Schema Backup", schema_backup))

    print("-" * 40)

    # Structure report
    structure_report = create_table_structure_backup()
    if structure_report:
        backups_created.append(("Structure Report", structure_report))

    print("=" * 40)
    print("🎉 Backup Summary")

    if backups_created:
        for backup_type, filepath in backups_created:
            file_size = os.path.getsize(filepath)
            print(f"✅ {backup_type}: {filepath} ({file_size:,} bytes)")
    else:
        print("❌ No backups were created successfully")

    print(f"\n📁 All backups stored in: data/backups/")
    return backups_created


if __name__ == "__main__":
    main()
