#!/usr/bin/env python3
"""
Script to truncate shifts table and create standard shift definitions
"""

import asyncio
import sys
from datetime import time

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Add the src directory to Python path so we can import our modules
sys.path.append("/home/osboxes/workspace/hrms-portal/Inspira-HRMS-BE")

from src.db.database import async_engine
from src.models.shift import Shift


async def create_shifts():
    """Create standard shifts after truncating the table"""

    # Define the shifts with their time ranges
    shifts_data = [
        {
            "name": "Morning",
            "code": "Morning",
            "description": "Morning shift (6:00 AM - 3:00 PM)",
            "start_time": time(6, 0),  # 6:00 AM
            "end_time": time(15, 0),  # 3:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
        },
        {
            "name": "General",
            "code": "General",
            "description": "General shift (9:00 AM - 6:00 PM)",
            "start_time": time(9, 0),  # 9:00 AM
            "end_time": time(18, 0),  # 6:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": True,
            "shift_type": "REGULAR",
        },
        {
            "name": "Noon",
            "code": "Noon",
            "description": "Noon shift (12:00 PM - 9:00 PM)",
            "start_time": time(12, 0),  # 12:00 PM
            "end_time": time(21, 0),  # 9:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
        },
        {
            "name": "Afternoon",
            "code": "Afternoon",
            "description": "Afternoon shift (2:00 PM - 11:00 PM)",
            "start_time": time(14, 0),  # 2:00 PM
            "end_time": time(23, 0),  # 11:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
        },
        {
            "name": "Evening",
            "code": "Evening",
            "description": "Evening shift (6:00 PM - 3:00 AM +1 day)",
            "start_time": time(18, 0),  # 6:00 PM
            "end_time": time(3, 0),  # 3:00 AM (next day)
            "duration_hours": 9.0,
            "is_overnight": True,  # Crosses midnight
            "is_active": True,
            "is_default": False,
            "shift_type": "NIGHT",
        },
        {
            "name": "Night",
            "code": "Night",
            "description": "Night shift (9:00 PM - 6:00 AM +1 day)",
            "start_time": time(21, 0),  # 9:00 PM
            "end_time": time(6, 0),  # 6:00 AM (next day)
            "duration_hours": 9.0,
            "is_overnight": True,  # Crosses midnight
            "is_active": True,
            "is_default": False,
            "shift_type": "NIGHT",
        },
        {
            "name": "SIDBI Morning",
            "code": "SIDBI_Morning",
            "description": "Morning Shift: 07:00 AM – 04:00 PM",
            "start_time": time(7, 0),  # 7:00 AM
            "end_time": time(16, 0),  # 4:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
        },
        # Additional common shift codes for roster management
        {
            "name": "Work Off",
            "code": "WO",
            "description": "Work Off / Day Off",
            "start_time": time(0, 0),  # Required field, using midnight
            "end_time": time(0, 0),  # Required field, using midnight
            "duration_hours": 0.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "OFF",
        },
        {
            "name": "Public Holiday",
            "code": "Public Holiday",
            "description": "Public Holiday",
            "start_time": time(0, 0),  # Required field, using midnight
            "end_time": time(0, 0),  # Required field, using midnight
            "duration_hours": 0.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "OFF",
        },
        {
            "name": "Compensatory Off",
            "code": "Comp OFF",
            "description": "Compensatory Off Day",
            "start_time": time(0, 0),  # Required field, using midnight
            "end_time": time(0, 0),  # Required field, using midnight
            "duration_hours": 0.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "OFF",
        },
    ]

    engine = async_engine

    try:
        async with engine.begin() as conn:
            print("🗑️  Truncating shifts table...")

            # Truncate the shifts table (removes all data)
            await conn.execute(text("TRUNCATE TABLE shifts RESTART IDENTITY CASCADE"))
            print("✅ Shifts table truncated successfully")

            print("\n📝 Creating new shifts...")

            # Insert new shifts
            for shift_data in shifts_data:
                print(f"   Creating shift: {shift_data['name']} ({shift_data['code']})")

                # Use raw SQL insert since we're in a connection context
                insert_query = text(
                    """
                    INSERT INTO shifts (id, name, code, description, start_time, end_time,
                                      duration_hours, is_overnight, is_active, is_default, shift_type, created_at, updated_at)
                    VALUES (gen_random_uuid(), :name, :code, :description, :start_time, :end_time,
                           :duration_hours, :is_overnight, :is_active, :is_default, :shift_type, NOW(), NOW())
                """
                )

                await conn.execute(
                    insert_query,
                    {
                        "name": shift_data["name"],
                        "code": shift_data["code"],
                        "description": shift_data["description"],
                        "start_time": shift_data["start_time"],
                        "end_time": shift_data["end_time"],
                        "duration_hours": shift_data["duration_hours"],
                        "is_overnight": shift_data["is_overnight"],
                        "is_active": shift_data["is_active"],
                        "is_default": shift_data["is_default"],
                        "shift_type": shift_data["shift_type"],
                    },
                )

            print(f"\n✅ Successfully created {len(shifts_data)} shifts!")

            # Verify the data
            print("\n📊 Verifying created shifts:")
            result = await conn.execute(
                text(
                    "SELECT name, code, description, start_time, end_time FROM shifts ORDER BY name"
                )
            )
            shifts = result.fetchall()

            for shift in shifts:
                time_info = (
                    f"{shift.start_time} - {shift.end_time}"
                    if shift.start_time
                    else "No specific time"
                )
                print(f"   ✓ {shift.name} ({shift.code}): {time_info}")

    except Exception as e:
        print(f"❌ Error creating shifts: {e}")
        raise
    finally:
        await engine.dispose()

    print(f"\n🎉 Shift creation completed successfully!")
    print("📋 Available shift codes for roster validation:")
    print("   - Morning, General, Noon, Afternoon, Evening, Night, SIDBI_Morning")
    print("   - WO (Work Off), Public Holiday, Comp OFF (Compensatory Off)")


if __name__ == "__main__":
    print("🚀 Starting shift creation process...")
    asyncio.run(create_shifts())
