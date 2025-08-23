#!/usr/bin/env python3
"""
Shift Setup Script
Creates default shift definitions for the HRMS system
"""

import os
import subprocess
import sys
import uuid
from datetime import datetime


def print_header(title):
    """Print formatted section header"""
    print(f"\n{'=' * 60}")
    print(f"⏰ {title}")
    print("=" * 60)


def print_step(step_num, description):
    """Print formatted step"""
    print(f"\n📋 Step {step_num}: {description}")
    print("-" * 40)


def execute_sql(sql_command, description="SQL execution"):
    """Execute SQL command via Docker PostgreSQL"""
    try:
        process = subprocess.Popen(
            [
                "docker",
                "exec",
                "-i",
                "inspira-hrms-db",
                "psql",
                "-U",
                "postgres",
                "-d",
                "InspiraHRDB",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        stdout, stderr = process.communicate(input=sql_command)

        if process.returncode == 0:
            return True, stdout
        else:
            print(f"❌ {description} failed:")
            print(stderr)
            return False, stderr

    except Exception as e:
        print(f"❌ Error in {description}: {str(e)}")
        return False, str(e)


def check_existing_shifts():
    """Check if shifts already exist"""
    print_step(1, "Checking Existing Shifts")

    sql = "SELECT COUNT(*) FROM shifts;"
    success, output = execute_sql(sql, "Shift count check")

    if success:
        # Extract count from output
        lines = output.strip().split("\n")
        for line in lines:
            if line.strip().isdigit():
                count = int(line.strip())
                if count > 0:
                    print(f"✅ {count} shifts already exist")
                    return count
                break
        print("📝 No shifts found, will create default shifts")
        return 0
    else:
        print("❌ Failed to check existing shifts")
        return -1


def create_default_shifts():
    """Create default shift definitions"""
    print_step(2, "Creating Default Shift Definitions")

    current_time = datetime.now().isoformat()

    # Define the shifts with their time ranges (based on the seed file)
    shifts_data = [
        {
            "name": "Morning",
            "code": "Morning",
            "description": "Morning shift (6:00 AM - 3:00 PM)",
            "start_time": "06:00:00",  # 6:00 AM
            "end_time": "15:00:00",  # 3:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
            "color_code": "#FF9800",  # Orange
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        {
            "name": "General",
            "code": "General",
            "description": "General shift (9:00 AM - 6:00 PM)",
            "start_time": "09:00:00",  # 9:00 AM
            "end_time": "18:00:00",  # 6:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": True,
            "shift_type": "REGULAR",
            "color_code": "#4CAF50",  # Green
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        {
            "name": "Noon",
            "code": "Noon",
            "description": "Noon shift (12:00 PM - 9:00 PM)",
            "start_time": "12:00:00",  # 12:00 PM
            "end_time": "21:00:00",  # 9:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
            "color_code": "#2196F3",  # Blue
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        {
            "name": "Afternoon",
            "code": "Afternoon",
            "description": "Afternoon shift (2:00 PM - 11:00 PM)",
            "start_time": "14:00:00",  # 2:00 PM
            "end_time": "23:00:00",  # 11:00 PM
            "duration_hours": 9.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "REGULAR",
            "color_code": "#9C27B0",  # Purple
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        {
            "name": "Evening",
            "code": "Evening",
            "description": "Evening shift (6:00 PM - 3:00 AM +1 day)",
            "start_time": "18:00:00",  # 6:00 PM
            "end_time": "03:00:00",  # 3:00 AM (next day)
            "duration_hours": 9.0,
            "is_overnight": True,  # Crosses midnight
            "is_active": True,
            "is_default": False,
            "shift_type": "NIGHT",
            "color_code": "#FF5722",  # Deep Orange
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        {
            "name": "Night",
            "code": "Night",
            "description": "Night shift (9:00 PM - 6:00 AM +1 day)",
            "start_time": "21:00:00",  # 9:00 PM
            "end_time": "06:00:00",  # 6:00 AM (next day)
            "duration_hours": 9.0,
            "is_overnight": True,  # Crosses midnight
            "is_active": True,
            "is_default": False,
            "shift_type": "NIGHT",
            "color_code": "#607D8B",  # Blue Grey
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        # Special shift codes for roster management
        {
            "name": "Work Off",
            "code": "WO",
            "description": "Work Off / Day Off",
            "start_time": "00:00:00",  # Required field, using midnight
            "end_time": "00:00:00",  # Required field, using midnight
            "duration_hours": 0.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "OFF",
            "color_code": "#9E9E9E",  # Grey
            "break_duration_minutes": 0,
            "meal_break_duration_minutes": 0,
        },
        {
            "name": "Holiday",
            "code": "Holiday",
            "description": "Public Holiday",
            "start_time": "00:00:00",  # Required field, using midnight
            "end_time": "00:00:00",  # Required field, using midnight
            "duration_hours": 0.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "OFF",
            "color_code": "#F44336",  # Red
            "break_duration_minutes": 0,
            "meal_break_duration_minutes": 0,
        },
        {
            "name": "Compensatory Off",
            "code": "Comp OFF",
            "description": "Compensatory Off Day",
            "start_time": "00:00:00",  # Required field, using midnight
            "end_time": "00:00:00",  # Required field, using midnight
            "duration_hours": 0.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "OFF",
            "color_code": "#795548",  # Brown
            "break_duration_minutes": 0,
            "meal_break_duration_minutes": 0,
        },
        # Additional flexible shift types
        {
            "name": "Flexible",
            "code": "Flexible",
            "description": "Flexible working hours (8 hours)",
            "start_time": "09:00:00",  # Default start time
            "end_time": "17:00:00",  # Default end time
            "duration_hours": 8.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "FLEXIBLE",
            "color_code": "#00BCD4",  # Cyan
            "break_duration_minutes": 60,
            "meal_break_duration_minutes": 60,
        },
        {
            "name": "Part Time Morning",
            "code": "PT-Morning",
            "description": "Part-time morning shift (9:00 AM - 1:00 PM)",
            "start_time": "09:00:00",  # 9:00 AM
            "end_time": "13:00:00",  # 1:00 PM
            "duration_hours": 4.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "PART_TIME",
            "color_code": "#8BC34A",  # Light Green
            "break_duration_minutes": 15,
            "meal_break_duration_minutes": 0,
        },
        {
            "name": "Part Time Evening",
            "code": "PT-Evening",
            "description": "Part-time evening shift (2:00 PM - 6:00 PM)",
            "start_time": "14:00:00",  # 2:00 PM
            "end_time": "18:00:00",  # 6:00 PM
            "duration_hours": 4.0,
            "is_overnight": False,
            "is_active": True,
            "is_default": False,
            "shift_type": "PART_TIME",
            "color_code": "#FFEB3B",  # Yellow
            "break_duration_minutes": 15,
            "meal_break_duration_minutes": 0,
        },
    ]

    sql_parts = []
    for shift_data in shifts_data:
        shift_id = str(uuid.uuid4())
        sql_parts.append(
            f"""
        INSERT INTO shifts (
            id, name, code, description, start_time, end_time,
            duration_hours, is_overnight, is_active, is_default, shift_type,
            color_code, break_duration_minutes, meal_break_duration_minutes,
            created_at, updated_at
        ) VALUES (
            '{shift_id}', '{shift_data["name"]}', '{shift_data["code"]}',
            '{shift_data["description"]}', '{shift_data["start_time"]}', '{shift_data["end_time"]}',
            {shift_data["duration_hours"]}, {shift_data["is_overnight"]}, {shift_data["is_active"]},
            {shift_data["is_default"]}, '{shift_data["shift_type"]}',
            '{shift_data["color_code"]}', {shift_data["break_duration_minutes"]},
            {shift_data["meal_break_duration_minutes"]},
            '{current_time}', '{current_time}'
        );"""
        )

    sql_command = "\n".join(sql_parts)

    success, output = execute_sql(sql_command, "Shift creation")

    if success:
        print(f"✅ Created {len(shifts_data)} default shift definitions")

        # Group shifts by type for display
        shift_types = {}
        for shift in shifts_data:
            shift_type = shift["shift_type"]
            if shift_type not in shift_types:
                shift_types[shift_type] = []
            shift_types[shift_type].append(shift)

        print("\n📋 Created Shift Categories:")
        for shift_type, shifts in shift_types.items():
            print(f"   📁 {shift_type}:")
            for shift in shifts:
                duration_text = (
                    f"{shift['duration_hours']}h" if shift["duration_hours"] > 0 else "No work"
                )
                time_text = (
                    f"{shift['start_time']}-{shift['end_time']}"
                    if shift["duration_hours"] > 0
                    else "N/A"
                )
                print(f"      - {shift['name']} ({shift['code']}): {time_text} [{duration_text}]")

        return True
    else:
        return False


def verify_shift_setup():
    """Verify shift setup"""
    print_step(3, "Verifying Shift Setup")

    # Check shift counts by type
    sql = """
    SELECT
        shift_type,
        COUNT(*) as count
    FROM shifts
    GROUP BY shift_type
    ORDER BY shift_type;
    """

    success, output = execute_sql(sql, "Shift verification by type")
    if success:
        print("✅ Shifts by Type:")
        lines = output.strip().split("\n")
        for line in lines:
            if "|" in line and not line.startswith("-") and "shift_type" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 2:
                    print(f"   - {parts[0]}: {parts[1]} shifts")

    # Check default shift
    sql = """
    SELECT name, code, start_time, end_time, duration_hours
    FROM shifts
    WHERE is_default = true;
    """

    success, output = execute_sql(sql, "Default shift verification")
    if success:
        lines = output.strip().split("\n")
        for line in lines:
            if "|" in line and not line.startswith("-") and "name" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 5:
                    print(
                        f"\n✅ Default Shift: {parts[0]} ({parts[1]}) - {parts[2]} to {parts[3]} ({parts[4]}h)"
                    )

    # Check night shifts
    sql = """
    SELECT name, code, description
    FROM shifts
    WHERE is_overnight = true
    ORDER BY name;
    """

    success, output = execute_sql(sql, "Night shift verification")
    if success:
        print(f"\n✅ Overnight Shifts:")
        lines = output.strip().split("\n")
        for line in lines:
            if "|" in line and not line.startswith("-") and "name" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 2:
                    print(f"   - {parts[0]} ({parts[1]})")

    # Summary count
    sql = "SELECT COUNT(*) as total_shifts FROM shifts WHERE is_active = true;"
    success, output = execute_sql(sql, "Total shift count")
    if success:
        lines = output.strip().split("\n")
        for line in lines:
            if line.strip().isdigit():
                count = int(line.strip())
                print(f"\n📊 Total Active Shifts: {count}")
                break

    return True


def assign_default_shift_to_admin():
    """Assign default shift to admin user for testing"""
    print_step(4, "Assigning Default Shift to Admin User")

    current_time = datetime.now().isoformat()

    sql = f"""
    DO $$
    DECLARE
        admin_user_id UUID;
        default_shift_id UUID;
    BEGIN
        -- Get admin user ID
        SELECT id INTO admin_user_id
        FROM employees
        WHERE email = 'hrms.admin@inspiraenterprise.com';

        -- Get default shift ID
        SELECT id INTO default_shift_id
        FROM shifts
        WHERE is_default = true
        LIMIT 1;

        -- Assign shift to admin if both exist
        IF admin_user_id IS NOT NULL AND default_shift_id IS NOT NULL THEN
            -- Check if assignment already exists
            IF NOT EXISTS (
                SELECT 1 FROM employee_shift_mappings
                WHERE employee_id = admin_user_id AND shift_id = default_shift_id AND is_active = true
            ) THEN
                INSERT INTO employee_shift_mappings (
                    id, employee_id, shift_id, is_active, is_permanent,
                    effective_from, assigned_by_id,
                    created_at, updated_at
                ) VALUES (
                    gen_random_uuid(), admin_user_id, default_shift_id, true, true,
                    '{current_time}', admin_user_id,
                    '{current_time}', '{current_time}'
                );
                RAISE NOTICE 'Assigned default shift to admin user';
            ELSE
                RAISE NOTICE 'Admin user already has shift assignment';
            END IF;
        ELSE
            RAISE NOTICE 'Admin user or default shift not found';
        END IF;
    END $$;
    """

    success, output = execute_sql(sql, "Admin shift assignment")
    if success:
        if "Assigned default shift" in output:
            print("✅ Default shift assigned to admin user")
        else:
            print("ℹ️  Admin shift assignment not needed (already exists or not found)")

    return True


def main():
    """Main execution function"""
    print_header("HRMS Shift Setup")
    print("This script sets up default shift definitions for the HRMS system.")

    try:
        # Step 1: Check existing shifts
        shift_count = check_existing_shifts()
        if shift_count == -1:
            return False

        # Step 2: Create shifts if needed
        if shift_count == 0:
            if not create_default_shifts():
                return False
        else:
            print("⏭️  Skipping shift creation (shifts already exist)")

        # Step 3: Verify setup
        if not verify_shift_setup():
            return False

        # Step 4: Assign default shift to admin
        if not assign_default_shift_to_admin():
            return False

        print_header("🎉 Setup Complete!")
        print("Shift definitions have been successfully set up!")
        print()
        print("📊 Summary:")
        print(
            "   ✅ Standard work shifts created (Morning, General, Noon, Afternoon, Evening, Night)"
        )
        print("   ✅ Special shift codes created (WO, Holiday, Comp OFF)")
        print("   ✅ Flexible and part-time shift options available")
        print("   ✅ Color coding assigned for visual identification")
        print("   ✅ Break and meal break durations configured")
        print("   ✅ Default shift assigned to admin user")
        print()
        print("🚀 Your HRMS system is now ready for shift scheduling!")
        print("💡 Use the shift codes in roster management and employee assignments")

        return True

    except KeyboardInterrupt:
        print("\n⚠️  Setup interrupted by user")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
