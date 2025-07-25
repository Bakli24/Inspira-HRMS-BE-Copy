"""
Global Shift Patterns Seed Script

This script creates common shift patterns used worldwide in various industries.
Supports multiple timezones and handles overnight shifts seamlessly.
"""

import asyncio
from datetime import time
from sqlalchemy import select
from src.db.database import get_async_session
from src.models.shift import Shift
from src.models.employee import Employee


class ShiftSeeder:
    """Seeder class for creating global shift patterns"""
    
    def __init__(self):
        self.shifts_data = [
            # Standard Day Shifts
            {
                "name": "Standard Morning",
                "code": "SM",
                "description": "Standard 8-hour morning shift commonly used in corporate environments",
                "start_time": time(9, 0),  # 09:00
                "duration_hours": 8.0,
                "break_duration_minutes": 60,  # 1 hour total breaks
                "meal_break_duration_minutes": 45,
                "shift_type": "REGULAR",
                "color_code": "#3498db",
                "is_default": True,
                "is_overnight": False,
            },
            {
                "name": "Early Morning",
                "code": "EM",
                "description": "Early morning shift for manufacturing and operations teams",
                "start_time": time(6, 0),  # 06:00
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "REGULAR",
                "color_code": "#e67e22",
                "is_overnight": False,
            },
            {
                "name": "Afternoon Shift",
                "code": "AS",
                "description": "Afternoon shift covering peak business hours",
                "start_time": time(14, 0),  # 14:00 (2 PM)
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "REGULAR",
                "color_code": "#27ae60",
                "is_overnight": False,
            },
            
            # Evening Shifts
            {
                "name": "Evening Shift",
                "code": "ES",
                "description": "Evening shift for extended business operations",
                "start_time": time(16, 0),  # 16:00 (4 PM)
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "REGULAR",
                "color_code": "#f39c12",
                "is_overnight": False,
            },
            {
                "name": "Late Evening",
                "code": "LE",
                "description": "Late evening shift for 24/7 operations",
                "start_time": time(20, 0),  # 20:00 (8 PM)
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "REGULAR",
                "color_code": "#9b59b6",
                "is_overnight": False,
            },
            
            # Night Shifts (Overnight)
            {
                "name": "Night Shift",
                "code": "NS",
                "description": "Standard overnight shift for 24/7 operations",
                "start_time": time(22, 0),  # 22:00 (10 PM)
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "NIGHT",
                "color_code": "#34495e",
                "is_overnight": True,
            },
            {
                "name": "Graveyard Shift",
                "code": "GS",
                "description": "Deep night shift covering midnight hours",
                "start_time": time(0, 0),   # 00:00 (Midnight)
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "NIGHT",
                "color_code": "#2c3e50",
                "is_overnight": True,
            },
            {
                "name": "Early Night",
                "code": "EN",
                "description": "Early night shift bridging evening to late night",
                "start_time": time(18, 0),  # 18:00 (6 PM)
                "duration_hours": 10.0,     # 10-hour shift
                "break_duration_minutes": 90,
                "meal_break_duration_minutes": 60,
                "shift_type": "NIGHT",
                "color_code": "#8e44ad",
                "is_overnight": True,
            },
            
            # Flexible and Part-time Shifts
            {
                "name": "General Flexible",
                "code": "GF",
                "description": "Flexible working hours for senior staff and consultants",
                "start_time": time(10, 0),  # 10:00
                "duration_hours": 7.5,
                "break_duration_minutes": 45,
                "meal_break_duration_minutes": 30,
                "shift_type": "FLEXIBLE", 
                "color_code": "#16a085",
                "is_overnight": False,
            },
            {
                "name": "Part-Time Morning",
                "code": "PTM",
                "description": "Part-time morning shift for reduced hour employees",
                "start_time": time(9, 30),  # 09:30
                "duration_hours": 4.0,
                "break_duration_minutes": 15,
                "meal_break_duration_minutes": 0,
                "shift_type": "PART_TIME",
                "color_code": "#1abc9c",
                "is_overnight": False,
            },
            {
                "name": "Part-Time Afternoon",
                "code": "PTA",
                "description": "Part-time afternoon shift for reduced hour employees",
                "start_time": time(13, 30),  # 13:30
                "duration_hours": 4.0,
                "break_duration_minutes": 15,
                "meal_break_duration_minutes": 0,
                "shift_type": "PART_TIME",
                "color_code": "#f1c40f",
                "is_overnight": False,
            },
            
            # Extended Shifts
            {
                "name": "12-Hour Day",
                "code": "12D",
                "description": "Extended 12-hour day shift for intensive operations",
                "start_time": time(7, 0),   # 07:00
                "duration_hours": 12.0,
                "break_duration_minutes": 120,  # 2 hours total breaks
                "meal_break_duration_minutes": 90,
                "shift_type": "EXTENDED",
                "color_code": "#d35400",
                "is_overnight": False,
            },
            {
                "name": "12-Hour Night", 
                "code": "12N",
                "description": "Extended 12-hour night shift for intensive operations",
                "start_time": time(19, 0),  # 19:00 (7 PM)
                "duration_hours": 12.0,
                "break_duration_minutes": 120,
                "meal_break_duration_minutes": 90,
                "shift_type": "EXTENDED",
                "color_code": "#c0392b",
                "is_overnight": True,
            },
            
            # Weekend Shifts
            {
                "name": "Weekend Day",
                "code": "WD",
                "description": "Weekend day shift for continuous operations",
                "start_time": time(8, 0),   # 08:00
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "WEEKEND",
                "color_code": "#e74c3c",
                "is_overnight": False,
            },
            {
                "name": "Weekend Night",
                "code": "WN",
                "description": "Weekend night shift for continuous operations",
                "start_time": time(21, 0),  # 21:00 (9 PM)
                "duration_hours": 9.0,
                "break_duration_minutes": 75,
                "meal_break_duration_minutes": 60,
                "shift_type": "WEEKEND",
                "color_code": "#ad1457",
                "is_overnight": True,
            },
            
            # International Business Shifts
            {
                "name": "US Business Hours",
                "code": "USB",
                "description": "Shift aligned with US Eastern business hours (for global teams)",
                "start_time": time(21, 30),  # 21:30 (for IST to EST alignment)
                "duration_hours": 8.5,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "INTERNATIONAL",
                "color_code": "#5dade2",
                "is_overnight": True,
            },
            {
                "name": "Europe Business Hours",
                "code": "EUB",
                "description": "Shift aligned with European business hours (for global teams)",
                "start_time": time(13, 30),  # 13:30 (for IST to CET alignment)
                "duration_hours": 8.0,
                "break_duration_minutes": 60,
                "meal_break_duration_minutes": 45,
                "shift_type": "INTERNATIONAL",
                "color_code": "#58d68d",
                "is_overnight": False,
            },
            {
                "name": "APAC Extended",
                "code": "APE",
                "description": "Extended APAC hours covering multiple Asian time zones",
                "start_time": time(7, 0),   # 07:00
                "duration_hours": 10.0,
                "break_duration_minutes": 90,
                "meal_break_duration_minutes": 60,
                "shift_type": "INTERNATIONAL",
                "color_code": "#f7dc6f",
                "is_overnight": False,
            },
            
            # Special Shifts
            {
                "name": "On-Call Standby",
                "code": "OCS",
                "description": "On-call standby shift for emergency response",
                "start_time": time(0, 0),   # 00:00
                "duration_hours": 24.0,     # 24-hour standby
                "break_duration_minutes": 0,
                "meal_break_duration_minutes": 0,
                "shift_type": "ON_CALL",
                "color_code": "#dc7633",
                "is_overnight": True,
            },
            {
                "name": "Split Shift",
                "code": "SS",
                "description": "Split shift with break in between (common in hospitality)",
                "start_time": time(11, 0),  # 11:00
                "duration_hours": 6.0,      # Actual work time (split across day)
                "break_duration_minutes": 30,
                "meal_break_duration_minutes": 30,
                "shift_type": "SPLIT",
                "color_code": "#bb8fce",
                "is_overnight": False,
            },
        ]
    
    async def get_admin_user(self, session) -> Employee:
        """Get the admin user for created_by field"""
        result = await session.execute(
            select(Employee).where(Employee.is_admin == True).limit(1)
        )
        admin = result.scalar_one_or_none()
        if not admin:
            # If no admin found, return None (will use null in database)
            return None
        return admin
    
    async def seed_shifts(self, session) -> None:
        """Create all shift patterns"""
        print("🚀 Starting shift patterns seeding...")
        
        # Get admin user for audit
        admin_user = await self.get_admin_user(session)
        admin_id = admin_user.id if admin_user else None
        
        created_count = 0
        updated_count = 0
        
        for shift_data in self.shifts_data:
            # Check if shift already exists
            result = await session.execute(
                select(Shift).where(Shift.code == shift_data["code"])
            )
            existing_shift = result.scalar_one_or_none()
            
            if existing_shift:
                # Update existing shift
                for key, value in shift_data.items():
                    if key not in ['code']:  # Don't update the code
                        setattr(existing_shift, key, value)
                existing_shift.updated_by_id = admin_id
                updated_count += 1
                print(f"📝 Updated shift: {shift_data['name']} ({shift_data['code']})")
            else:
                # Create new shift
                shift_data['created_by_id'] = admin_id
                shift_data['updated_by_id'] = admin_id
                
                new_shift = Shift(**shift_data)
                session.add(new_shift)
                created_count += 1
                print(f"✨ Created shift: {shift_data['name']} ({shift_data['code']})")
        
        await session.commit()
        
        print(f"\n✅ Shift seeding completed!")
        print(f"📊 Summary:")
        print(f"   - Created: {created_count} shifts")
        print(f"   - Updated: {updated_count} shifts")
        print(f"   - Total: {created_count + updated_count} shifts processed")
        
        # Display shift summary by type
        await self.display_shift_summary(session)
    
    async def display_shift_summary(self, session) -> None:
        """Display summary of created shifts by type"""
        print(f"\n📈 Shift Summary by Type:")
        
        result = await session.execute(select(Shift).where(Shift.is_active == True))
        shifts = result.scalars().all()
        
        shift_types = {}
        overnight_count = 0
        
        for shift in shifts:
            shift_type = shift.shift_type or "UNDEFINED"
            if shift_type not in shift_types:
                shift_types[shift_type] = []
            shift_types[shift_type].append(shift)
            
            if shift.is_overnight:
                overnight_count += 1
        
        for shift_type, type_shifts in shift_types.items():
            print(f"   {shift_type}: {len(type_shifts)} shifts")
            for shift in type_shifts:
                overnight_indicator = " 🌙" if shift.is_overnight else ""
                default_indicator = " ⭐" if shift.is_default else ""
                print(f"     - {shift.name} ({shift.code}): {shift.start_time.strftime('%H:%M')} - {shift.calculated_end_time.strftime('%H:%M')} ({shift.duration_hours}h){overnight_indicator}{default_indicator}")
        
        print(f"\n🔢 Statistics:")
        print(f"   - Total active shifts: {len(shifts)}")
        print(f"   - Overnight shifts: {overnight_count}")
        print(f"   - Day shifts: {len(shifts) - overnight_count}")
        print(f"   - Shift types: {len(shift_types)}")


async def run_shift_seeder():
    """Main function to run the shift seeder"""
    seeder = ShiftSeeder()
    
    async for session in get_async_session():
        try:
            await seeder.seed_shifts(session)
        except Exception as e:
            print(f"❌ Error during shift seeding: {str(e)}")
            await session.rollback()
            raise
        finally:
            await session.close()


if __name__ == "__main__":
    print("🏢 Inspira HRMS - Global Shift Patterns Seeder")
    print("=" * 50)
    asyncio.run(run_shift_seeder())