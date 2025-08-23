"""
Simple script to create file upload tables directly
"""

import asyncio

from sqlalchemy import text

from src.db.database import get_async_session


async def create_file_tables():
    async for session in get_async_session():
        try:
            print("Creating file upload tables...")

            # Create uploaded_files table
            await session.execute(
                text(
                    """
                CREATE TABLE IF NOT EXISTS uploaded_files (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    original_filename VARCHAR(255) NOT NULL,
                    stored_filename VARCHAR(255) UNIQUE NOT NULL,
                    file_hash VARCHAR(64) NOT NULL,
                    file_path VARCHAR(500) NOT NULL,
                    relative_path VARCHAR(500) NOT NULL,
                    category VARCHAR(50) NOT NULL,
                    mime_type VARCHAR(100) NOT NULL,
                    file_extension VARCHAR(10) NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    size_mb FLOAT NOT NULL,
                    uploaded_by UUID REFERENCES employees(id),
                    uploaded_at TIMESTAMP DEFAULT NOW() NOT NULL,
                    is_valid BOOLEAN DEFAULT TRUE,
                    is_processed BOOLEAN DEFAULT FALSE,
                    processing_status VARCHAR(50),
                    processing_error TEXT,
                    processed_at TIMESTAMP,
                    processed_by UUID REFERENCES employees(id),
                    is_active BOOLEAN DEFAULT TRUE,
                    deleted_at TIMESTAMP,
                    deleted_by UUID REFERENCES employees(id),
                    deletion_reason TEXT,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW(),
                    file_metadata TEXT
                )
            """
                )
            )

            # Create indexes for uploaded_files
            indexes = [
                "CREATE INDEX IF NOT EXISTS ix_uploaded_files_hash ON uploaded_files(file_hash)",
                "CREATE INDEX IF NOT EXISTS ix_uploaded_files_category ON uploaded_files(category)",
                "CREATE INDEX IF NOT EXISTS ix_uploaded_files_category_active ON uploaded_files(category, is_active)",
                "CREATE INDEX IF NOT EXISTS ix_uploaded_files_uploaded_by_date ON uploaded_files(uploaded_by, uploaded_at)",
                "CREATE INDEX IF NOT EXISTS ix_uploaded_files_processing_status ON uploaded_files(processing_status)",
                "CREATE INDEX IF NOT EXISTS ix_uploaded_files_hash_category ON uploaded_files(file_hash, category)",
            ]

            for index_sql in indexes:
                await session.execute(text(index_sql))

            # Create shift_schedule_uploads table
            await session.execute(
                text(
                    """
                CREATE TABLE IF NOT EXISTS shift_schedule_uploads (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    file_id UUID NOT NULL REFERENCES uploaded_files(id),
                    schedule_month INTEGER,
                    schedule_year INTEGER,
                    schedule_period VARCHAR(50),
                    total_employees INTEGER,
                    total_assignments INTEGER,
                    successful_assignments INTEGER,
                    failed_assignments INTEGER,
                    validation_errors TEXT,
                    validation_warnings TEXT,
                    import_status VARCHAR(50) DEFAULT 'pending',
                    import_started_at TIMESTAMP,
                    import_completed_at TIMESTAMP,
                    import_error TEXT,
                    uploaded_by UUID NOT NULL REFERENCES employees(id),
                    processed_by UUID REFERENCES employees(id),
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """
                )
            )

            # Create indexes for shift_schedule_uploads
            shift_indexes = [
                "CREATE INDEX IF NOT EXISTS ix_shift_uploads_period ON shift_schedule_uploads(schedule_year, schedule_month)",
                "CREATE INDEX IF NOT EXISTS ix_shift_uploads_status ON shift_schedule_uploads(import_status)",
                "CREATE INDEX IF NOT EXISTS ix_shift_uploads_user_date ON shift_schedule_uploads(uploaded_by, created_at)",
            ]

            for index_sql in shift_indexes:
                await session.execute(text(index_sql))

            await session.commit()
            print("✅ File upload tables created successfully!")

        except Exception as e:
            print(f"❌ Error creating tables: {e}")
            await session.rollback()
        finally:
            await session.close()


if __name__ == "__main__":
    asyncio.run(create_file_tables())
