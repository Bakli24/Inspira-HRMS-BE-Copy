#!/usr/bin/env python3
"""
Script to check punch records for a specific employee
Usage: python check_punch_records.py <employee_id> [date]
Example: python check_punch_records.py IEIPL2708 2025-09-17
"""

import asyncio
import sys
from datetime import datetime, date

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Add the src directory to Python path so we can import our modules
sys.path.append("/HRMS/Project/Inspira-HRMS-BE")

from src.db.database import async_engine


async def check_punch_records_for_employee(employee_id: str, target_date_str: str = None):
    """Check punch records for specific employee and optionally specific date"""

    engine = async_engine

    try:
        async with engine.begin() as conn:
            print(f"🔍 Checking punch records for Employee: {employee_id}")
            if target_date_str:
                target_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()
                print(f"    Date filter: {target_date_str}")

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

            # Check punch records
            print("   • Checking punch records...")
            if target_date_str:
                # Check specific date
                result = await conn.execute(text("""
                    SELECT punch_id, date, punch_in, punch_out, total_hours, punch_status,
                           location_validation_status, created_at
                    FROM punch_records
                    WHERE employee_id = :emp_uuid AND date = :target_date
                    ORDER BY created_at DESC
                """), {"emp_uuid": employee_uuid, "target_date": target_date})
            else:
                # Check all recent records (last 30 days)
                result = await conn.execute(text("""
                    SELECT punch_id, date, punch_in, punch_out, total_hours, punch_status,
                           location_validation_status, created_at
                    FROM punch_records
                    WHERE employee_id = :emp_uuid AND date >= CURRENT_DATE - INTERVAL '30 days'
                    ORDER BY date DESC, created_at DESC
                    LIMIT 20
                """), {"emp_uuid": employee_uuid})

            punch_records = result.fetchall()

            if not punch_records:
                if target_date_str:
                    print(f"   ❌ No punch records found for {employee_id} on {target_date_str}")
                else:
                    print(f"   ❌ No punch records found for {employee_id} in the last 30 days")
                return False

            print(f"   📋 Found {len(punch_records)} punch record(s):")
            for i, record in enumerate(punch_records, 1):
                punch_in_str = record.punch_in.strftime("%H:%M:%S") if record.punch_in else "Not punched in"
                punch_out_str = record.punch_out.strftime("%H:%M:%S") if record.punch_out else "Not punched out"
                created_str = record.created_at.strftime("%Y-%m-%d %H:%M:%S") if record.created_at else "Unknown"

                print(f"      {i}. Punch ID: {record.punch_id}")
                print(f"         Date: {record.date}")
                print(f"         Punch In: {punch_in_str}")
                print(f"         Punch Out: {punch_out_str}")
                print(f"         Total Hours: {record.total_hours}")
                print(f"         Status: {record.punch_status}")
                print(f"         Location Status: {record.location_validation_status}")
                print(f"         Created: {created_str}")
                print()

            return True

    except Exception as e:
        print(f"❌ Error checking punch records: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python check_punch_records.py <employee_id> [date]")
        print("Example: python check_punch_records.py IEIPL2708 2025-09-17")
        sys.exit(1)

    employee_id = sys.argv[1]
    target_date = sys.argv[2] if len(sys.argv) > 2 else None

    # Validate date format if provided
    if target_date:
        try:
            datetime.strptime(target_date, "%Y-%m-%d")
        except ValueError:
            print("❌ Invalid date format. Please use YYYY-MM-DD format.")
            sys.exit(1)

    print(f"🚀 Checking punch records...")

    success = asyncio.run(check_punch_records_for_employee(employee_id, target_date))

    if success:
        print(f"\n✅ Punch record check completed successfully!")
    else:
        print(f"\n❌ No punch records found!")