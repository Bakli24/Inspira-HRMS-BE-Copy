#!/usr/bin/env python3
"""
Simple Roster Data Truncation Script
Safely truncates all roster-related data from the database
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text, select, func
from src.core.config import get_settings
from src.models.roster import RosterSubmission, RosterEntry, RosterProcessingLog

settings = get_settings()

async def truncate_roster_data():
    """Truncate all roster-related data"""
    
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
            # Delete in order (respecting foreign key constraints)
            print("   🔸 Deleting roster processing logs...")
            await session.execute(text("DELETE FROM roster_processing_logs"))
            
            print("   🔸 Deleting roster entries...")
            await session.execute(text("DELETE FROM roster_entries"))
            
            print("   🔸 Deleting roster submissions...")
            await session.execute(text("DELETE FROM roster_submissions"))
            
            # Commit the transaction
            await session.commit()
            
            print("✅ All roster data has been successfully deleted!")
            
            # Verify deletion
            print("🔍 Verifying deletion...")
            submissions_count = await session.scalar(select(func.count(RosterSubmission.id)))
            entries_count = await session.scalar(select(func.count(RosterEntry.id)))
            logs_count = await session.scalar(select(func.count(RosterProcessingLog.id)))
            
            print(f"📊 After deletion:")
            print(f"   - Roster Submissions: {submissions_count}")
            print(f"   - Roster Entries: {entries_count}")
            print(f"   - Processing Logs: {logs_count}")
            
            if submissions_count == 0 and entries_count == 0 and logs_count == 0:
                print("✅ Deletion verified successfully!")
                return True
            else:
                print("⚠️  Warning: Some data may still remain")
                return False
                
        except Exception as e:
            await session.rollback()
            print(f"❌ Error during deletion: {str(e)}")
            return False

if __name__ == "__main__":
    print("🗑️  Simple Roster Data Deletion")
    print("=" * 40)
    print("This will DELETE ALL roster data from the database!")
    print("")
    
    response = input("Are you sure? Type 'YES' to confirm: ")
    
    if response.upper() == "YES":
        success = asyncio.run(truncate_roster_data())
        
        if success:
            print("")
            print("🎉 Roster data deletion completed successfully!")
            print("📁 You can now upload your new roster file.")
        else:
            print("")
            print("❌ Roster data deletion failed!")
    else:
        print("❌ Operation cancelled")