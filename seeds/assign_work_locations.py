#!/usr/bin/env python3
"""
Assign work locations to demo users
"""

import asyncio
import sys
import os
from datetime import datetime, date
from uuid import uuid4
import random

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update, text
from src.core.config import get_settings
from src.models.employee import Employee
from src.models.location import Location

settings = get_settings()

async def assign_work_locations():
    """Assign work locations to demo users"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        print("🏢 Assigning Work Locations to Users")
        print("=" * 50)
        
        # Get all employees and locations
        employees_result = await session.execute(select(Employee))
        employees = list(employees_result.scalars().all())
        
        locations_result = await session.execute(select(Location))
        locations = {loc.name: loc for loc in locations_result.scalars().all()}
        
        print(f"📊 Found {len(employees)} employees and {len(locations)} locations")
        
        # Define work location assignments (can be different from base location)
        work_location_assignments = {
            "sarah.johnson@inspira.com": "San Francisco HQ",  # Same as base
            "raj.patel@inspira.com": "Bangalore Office",     # Same as base  
            "maria.garcia@inspira.com": "New York Office",   # Same as base
            "james.smith@inspira.com": "London Office",      # Same as base
            "yuki.tanaka@inspira.com": "Remote - Global",    # Different - works remote
            "hans.mueller@inspira.com": "Berlin Office",     # Same as base
            "fatima.alzahra@inspira.com": "Dubai Office",    # Same as base
            "liam.oconnor@inspira.com": "Sydney Office",     # Same as base
            "priya.sharma@inspira.com": "Remote - Global",   # Different - works remote
            "jean.dupont@inspira.com": "Remote - Global",    # Same as base
            "chen.wei@inspira.com": "Singapore Office",      # Same as base
            "sofia.rossi@inspira.com": "Remote - Global",    # Same as base
            "ahmed.hassan@inspira.com": "Dubai Office",      # Same as base
            "anna.kowalski@inspira.com": "Berlin Office",    # Same as base
            "carlos.rodriguez@inspira.com": "São Paulo Office"  # Same as base
        }
        
        updated_count = 0
        
        # Assign work locations
        for employee in employees:
            if employee.email in work_location_assignments:
                location_name = work_location_assignments[employee.email]
                
                if location_name not in locations:
                    print(f"  ⚠️  Location {location_name} not found for {employee.email}")
                    continue
                
                location = locations[location_name]
                
                try:
                    await session.execute(
                        update(Employee)
                        .where(Employee.id == employee.id)
                        .values(work_location_id=location.id)
                    )
                    
                    updated_count += 1
                    print(f"  ✅ {employee.full_name}: Work Location → {location_name}")
                    
                except Exception as e:
                    print(f"  ❌ Failed to update {employee.full_name}: {str(e)[:50]}...")
        
        await session.commit()
        
        print(f"\n🎉 Work Location Assignment Complete!")
        print(f"📊 Summary:")
        print(f"   - Updated {updated_count} employees with work locations")
        
        # Show work arrangement summary
        print(f"\n🏢 Work Arrangement Summary:")
        
        # Group by work location type
        office_workers = []
        remote_workers = []
        
        for email, location_name in work_location_assignments.items():
            employee_name = None
            for emp in employees:
                if emp.email == email:
                    employee_name = emp.full_name
                    break
            
            if employee_name:
                if "Remote" in location_name:
                    remote_workers.append(employee_name)
                else:
                    office_workers.append(f"{employee_name} ({location_name})")
        
        print(f"   🏢 Office Workers ({len(office_workers)}):")
        for worker in office_workers:
            print(f"      - {worker}")
        
        print(f"   🏠 Remote Workers ({len(remote_workers)}):")
        for worker in remote_workers:
            print(f"      - {worker}")

if __name__ == "__main__":
    asyncio.run(assign_work_locations())