#!/usr/bin/env python3
"""
Script to truncate punch in/out records tables
"""

import asyncio
import sys

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Add the src directory to Python path so we can import our modules
sys.path.append("/home/osboxes/workspace/hrms-portal/Inspira-HRMS-BE")

from src.db.database import async_engine


async def truncate_punch_records():
    """Truncate punch records and attendance records tables"""

    engine = async_engine

    try:
        async with engine.begin() as conn:
            print("🗑️  Truncating punch and attendance records...")

            # Truncate attendance records first (has foreign key references to punch records)
            print("   • Truncating attendance_records table...")
            await conn.execute(text("TRUNCATE TABLE attendance_records RESTART IDENTITY CASCADE"))
            print("   ✅ attendance_records table truncated successfully")

            # Truncate punch records table
            print("   • Truncating punch_records table...")
            await conn.execute(text("TRUNCATE TABLE punch_records RESTART IDENTITY CASCADE"))
            print("   ✅ punch_records table truncated successfully")

            # Reset regularization quotas (since punch data is cleared, quota should be reset)
            print("   • Resetting regularization quotas...")
            result = await conn.execute(
                text(
                    "UPDATE regularization_quotas SET regularizations_used = 0, updated_at = CURRENT_TIMESTAMP"
                )
            )
            print(f"   ✅ Regularization quotas reset ({result.rowcount} records updated)")

            print("\n📊 Verifying tables are empty:")

            # Verify punch_records is empty
            result = await conn.execute(text("SELECT COUNT(*) as count FROM punch_records"))
            punch_count = result.fetchone().count
            print(f"   📋 punch_records: {punch_count} records")

            # Verify attendance_records is empty
            result = await conn.execute(text("SELECT COUNT(*) as count FROM attendance_records"))
            attendance_count = result.fetchone().count
            print(f"   📋 attendance_records: {attendance_count} records")

            # Verify regularization quotas are reset
            result = await conn.execute(
                text(
                    "SELECT COUNT(*) as count FROM regularization_quotas WHERE regularizations_used > 0"
                )
            )
            quota_count = result.fetchone().count
            print(f"   📋 regularization_quotas with usage > 0: {quota_count} records")

            if punch_count == 0 and attendance_count == 0 and quota_count == 0:
                print("\n✅ All punch and attendance records successfully cleared!")
                print("✅ Regularization quotas reset to 0!")
            else:
                print("\n⚠️  Warning: Some records may not have been cleared completely")

    except Exception as e:
        print(f"❌ Error truncating punch records: {e}")
        raise
    finally:
        await engine.dispose()

    print(f"\n🎉 Punch records truncation completed successfully!")
    print("💡 Note: This operation:")
    print("   - Removes all punch in/out records")
    print("   - Removes all attendance summaries")
    print("   - Resets regularization quotas to 0")
    print("   - Resets auto-increment sequences")
    print("   - Cannot be undone - use with caution!")


if __name__ == "__main__":
    print("🚀 Starting punch records truncation process...")
    print("⚠️  WARNING: This will permanently delete ALL punch and attendance records!")

    # Safety confirmation
    confirm = input("Are you sure you want to proceed? Type 'YES' to continue: ")
    if confirm != "YES":
        print("❌ Operation cancelled.")
        sys.exit(0)

    asyncio.run(truncate_punch_records())
