#!/usr/bin/env python3
"""
Script to debug shift assignment issues for specific employee and dates
"""

import asyncio
import sys
from datetime import datetime, date, time, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Add the src directory to Python path so we can import our modules
sys.path.append("/HRMS/Project/Inspira-HRMS-BE")

from src.db.database import async_engine


async def debug_shift_assignment(employee_id: str, target_date_str: str):
    """Debug shift assignment for specific employee and date"""

    target_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    engine = async_engine

    try:
        async with engine.begin() as conn:
            print(f"🔍 Debugging shift assignment for {employee_id} on {target_date}")

            # Get employee info
            result = await conn.execute(text(
                "SELECT id, employee_id, first_name, last_name, timezone FROM employees WHERE employee_id = :emp_id"
            ), {"emp_id": employee_id})

            employee_row = result.fetchone()
            if not employee_row:
                print(f"❌ Employee {employee_id} not found!")
                return

            employee_uuid = employee_row.id
            employee_name = f"{employee_row.first_name} {employee_row.last_name}"
            employee_timezone = employee_row.timezone or "UTC"
            print(f"✅ Employee: {employee_name} (UUID: {employee_uuid})")
            print(f"🌍 Employee timezone: {employee_timezone}")

            # Check roster entries for multiple dates around target date
            check_dates = [
                target_date - timedelta(days=1),
                target_date,
                target_date + timedelta(days=1)
            ]

            print(f"\n📅 Checking roster entries:")
            for check_date in check_dates:
                result = await conn.execute(text("""
                    SELECT r.roster_date, r.shift_code, r.is_week_off, r.is_processed, r.created_at,
                           s.id as shift_id, s.name as shift_name, s.is_overnight, s.start_time, s.end_time, s.duration_hours
                    FROM roster_entries r
                    LEFT JOIN shifts s ON r.shift_id = s.id
                    WHERE r.employee_id = :emp_uuid AND r.roster_date = :check_date
                    ORDER BY r.created_at DESC
                """), {"emp_uuid": employee_uuid, "check_date": check_date})

                roster_entries = result.fetchall()

                if roster_entries:
                    print(f"  📋 {check_date}:")
                    for entry in roster_entries:
                        shift_info = f"{entry.shift_name} (ID: {entry.shift_id})" if entry.shift_id else f"Code: {entry.shift_code}"
                        overnight_info = f" [OVERNIGHT: {entry.is_overnight}]" if entry.shift_id else ""
                        timing_info = ""
                        if entry.start_time and entry.duration_hours:
                            end_time = (datetime.combine(date.today(), entry.start_time) + timedelta(hours=entry.duration_hours)).time()
                            timing_info = f" ({entry.start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')})"

                        print(f"    • {shift_info}{overnight_info}{timing_info}")
                        print(f"      Week Off: {entry.is_week_off}, Processed: {entry.is_processed}")
                        print(f"      Created: {entry.created_at}")
                else:
                    print(f"  ❌ {check_date}: No roster entry found")

            # Check shift mappings
            print(f"\n🔄 Checking shift mappings:")
            result = await conn.execute(text("""
                SELECT esm.effective_from, esm.effective_to, esm.is_active,
                       s.id as shift_id, s.name as shift_name, s.is_overnight, s.start_time, s.duration_hours
                FROM employee_shift_mappings esm
                JOIN shifts s ON esm.shift_id = s.id
                WHERE esm.employee_id = :emp_uuid
                  AND esm.is_active = true
                  AND esm.effective_from <= :target_date
                  AND (esm.effective_to IS NULL OR esm.effective_to >= :target_date)
                ORDER BY esm.effective_from DESC
            """), {"emp_uuid": employee_uuid, "target_date": target_date})

            shift_mappings = result.fetchall()
            if shift_mappings:
                for mapping in shift_mappings:
                    end_time = (datetime.combine(date.today(), mapping.start_time) + timedelta(hours=mapping.duration_hours)).time()
                    timing_info = f"({mapping.start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')})"
                    print(f"  • {mapping.shift_name} [OVERNIGHT: {mapping.is_overnight}] {timing_info}")
                    print(f"    Effective: {mapping.effective_from} to {mapping.effective_to or 'Present'}")
            else:
                print("  ❌ No active shift mappings found")

            # Test shift date calculation with current logic
            print(f"\n🧮 Testing shift date calculation:")

            # Simulate current time as 12:22 AM IST on Sept 18th
            ist_time = datetime(2025, 9, 18, 0, 22, 0)  # 12:22 AM Sept 18th IST
            print(f"📍 Simulated current time: {ist_time} IST")

            # Convert to UTC (IST is UTC+5:30)
            utc_time = ist_time - timedelta(hours=5, minutes=30)
            print(f"📍 UTC equivalent: {utc_time} UTC")

            # Test with night shift rollover logic
            night_shift_rollover = time(12, 0)  # Noon

            if ist_time.time() < night_shift_rollover:
                # Before noon, should belong to previous day's night shift
                expected_shift_date = ist_time.date() - timedelta(days=1)
                print(f"🌙 Before noon → Should use PREVIOUS day's shift: {expected_shift_date}")
            else:
                # After noon, belongs to today's shift
                expected_shift_date = ist_time.date()
                print(f"☀️ After noon → Should use TODAY's shift: {expected_shift_date}")

            # Check what roster entry exists for the expected shift date
            print(f"\n✅ Expected behavior:")
            print(f"   Current time: 12:22 AM IST (Sept 18th)")
            print(f"   Expected shift date: {expected_shift_date} (Sept 17th)")
            print(f"   Should show: Night shift assigned for Sept 17th")

    except Exception as e:
        print(f"❌ Error debugging shift assignment: {e}")
        raise
    finally:
        await engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python check_shift_assignment.py <employee_id> <date>")
        print("Example: python check_shift_assignment.py IEIPL2708 2025-09-17")
        sys.exit(1)

    employee_id = sys.argv[1]
    target_date = sys.argv[2]

    # Validate date format
    try:
        datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        print("❌ Invalid date format. Please use YYYY-MM-DD format.")
        sys.exit(1)

    print(f"🚀 Starting shift assignment debugging...")
    asyncio.run(debug_shift_assignment(employee_id, target_date))