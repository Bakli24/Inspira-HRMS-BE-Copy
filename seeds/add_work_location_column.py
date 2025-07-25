#!/usr/bin/env python3
"""
Simple script to add work_location_id column to employees table
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from src.core.config import get_settings

settings = get_settings()

async def add_work_location_column():
    """Add work_location_id column to employees table"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        print("🔧 Adding work_location_id column to employees table")
        
        try:
            # Check if column already exists
            check_sql = """
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='employees' AND column_name='work_location_id';
            """
            result = await session.execute(text(check_sql))
            existing = result.scalar_one_or_none()
            
            if existing:
                print("  ⏭️  Column work_location_id already exists")
                return
            
            # Add the column
            alter_sql = """
            ALTER TABLE employees 
            ADD COLUMN work_location_id UUID REFERENCES locations(id);
            """
            await session.execute(text(alter_sql))
            await session.commit()
            
            print("  ✅ Successfully added work_location_id column")
            
        except Exception as e:
            print(f"  ❌ Failed to add column: {str(e)}")
            await session.rollback()

if __name__ == "__main__":
    asyncio.run(add_work_location_column())