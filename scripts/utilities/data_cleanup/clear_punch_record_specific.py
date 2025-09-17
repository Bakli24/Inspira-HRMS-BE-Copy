#!/usr/bin/env python3
"""
Script to clear punch records for a specific employee and date
Usage: python clear_punch_record_specific.py <employee_id> <date>
Example: python clear_punch_record_specific.py IEIPL2708 2025-01-18
"""

import asyncio
import sys
from datetime import datetime, date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Add the src directory to Python path so we can import our modules
sys.path.append("/HRMS/Project/Inspira-HRMS-BE")

from src.db.database import async_engine


async def clear_punch_record_for_employee_date(employee_id: str, target_date_str: str):
    """Clear punch record for specific employee and date"""

    # Convert string date to date object
    target_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()

    engine = async_engine

    try:
        async with engine.begin() as conn:
            print(f"🗑️  Clearing punch record for Employee: {employee_id}, Date: {target_date_str}")

            # First, get the employee UUID from employee_id
            print("   • Looking up employee...")
            result = await conn.execute(text(
                "SELECT id, employee_id, first_name, last_name FROM employees WHERE employee_id = :emp_id"
            ), {"emp_id": employee_id})

            employee_row = result.fetchone()
            if not employee_row:
                print(f"   ❌ Employee {employee_id} not found!")
                return False

            employee_uuid = employee_row.id
            employee_name = f"{employee_row.first_name} {employee_row.last_name}"
            print(f"   ✅ Found employee: {employee_name} (UUID: {employee_uuid})")

            # Check if punch record exists for the date
            print("   • Checking for existing punch records...")
            result = await conn.execute(text("""
                SELECT punch_id, date, punch_in, punch_out, total_hours, punch_status
                FROM punch_records
                WHERE employee_id = :emp_uuid AND date = :target_date
            """), {"emp_uuid": employee_uuid, "target_date": target_date})

            punch_records = result.fetchall()
            if not punch_records:
                print(f"   ❌ No punch records found for {employee_id} on {target_date}")
                return False

            print(f"   📋 Found {len(punch_records)} punch record(s):")
            for record in punch_records:
                punch_in_str = record.punch_in.strftime("%H:%M:%S") if record.punch_in else "Not punched in"
                punch_out_str = record.punch_out.strftime("%H:%M:%S") if record.punch_out else "Not punched out"
                print(f"      • Punch ID: {record.punch_id}")
                print(f"        Date: {record.date}")
                print(f"        Punch In: {punch_in_str}")
                print(f"        Punch Out: {punch_out_str}")
                print(f"        Total Hours: {record.total_hours}")
                print(f"        Status: {record.punch_status}")

            # Safety confirmation
            print(f"\n⚠️  WARNING: This will permanently delete {len(punch_records)} punch record(s)!")
            try:
                confirm = input("Are you sure you want to proceed? Type 'YES' to continue: ")
                if confirm != "YES":
                    print("❌ Operation cancelled.")
                    return False
            except EOFError:
                # Non-interactive mode, assume YES for automated scripts
                print("Non-interactive mode detected, proceeding with deletion...")
                confirm = "YES"

            # Delete related attendance records first (if any)
            print("   • Deleting related attendance records...")
            result = await conn.execute(text("""
                DELETE FROM attendance_records
                WHERE employee_id = :emp_uuid AND attendance_date = :target_date
            """), {"emp_uuid": employee_uuid, "target_date": target_date})
            print(f"   ✅ Deleted {result.rowcount} attendance record(s)")

            # Delete the punch records
            print("   • Deleting punch records...")
            result = await conn.execute(text("""
                DELETE FROM punch_records
                WHERE employee_id = :emp_uuid AND date = :target_date
            """), {"emp_uuid": employee_uuid, "target_date": target_date})
            deleted_count = result.rowcount
            print(f"   ✅ Deleted {deleted_count} punch record(s)")

            # Verify deletion
            print("   • Verifying deletion...")
            result = await conn.execute(text("""
                SELECT COUNT(*) as count FROM punch_records
                WHERE employee_id = :emp_uuid AND date = :target_date
            """), {"emp_uuid": employee_uuid, "target_date": target_date})
            remaining_count = result.fetchone().count

            if remaining_count == 0:
                print(f"\n✅ Successfully cleared punch records for {employee_id} on {target_date_str}!")
                print(f"   • Employee: {employee_name}")
                print(f"   • Date: {target_date_str}")
                print(f"   • Records deleted: {deleted_count}")
                return True
            else:
                print(f"\n⚠️  Warning: {remaining_count} punch record(s) still remain!")
                return False

    except Exception as e:
        print(f"❌ Error clearing punch record: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python clear_punch_record_specific.py <employee_id> <date>")
        print("Example: python clear_punch_record_specific.py IEIPL2708 2025-01-18")
        sys.exit(1)

    employee_id = sys.argv[1]
    target_date = sys.argv[2]

    # Validate date format
    try:
        datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        print("❌ Invalid date format. Please use YYYY-MM-DD format.")
        sys.exit(1)

    print(f"🚀 Starting punch record cleanup for {employee_id} on {target_date}...")

    success = asyncio.run(clear_punch_record_for_employee_date(employee_id, target_date))

    if success:
        print(f"\n🎉 Punch record cleanup completed successfully!")
        print("💡 The employee can now punch in/out normally for this date.")
    else:
        print(f"\n❌ Punch record cleanup failed!")
        sys.exit(1)