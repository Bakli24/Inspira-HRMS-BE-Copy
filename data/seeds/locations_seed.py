#!/usr/bin/env python3
"""
Locations Seed Script
Creates comprehensive location structure for global HRMS system
"""

import asyncio
import sys
import os
from datetime import datetime, date
from uuid import uuid4

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, text
from src.core.config import get_settings
from src.models.location import Location
from src.models.country import Country

settings = get_settings()

async def create_locations():
    """Create comprehensive global location structure"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    # Global locations data with major tech hubs and business centers
    locations_data = [
        # North America
        {
            "name": "san_francisco_hq",
            "display_name": "San Francisco HQ",
            "description": "Corporate headquarters and main development center",
            "location_type": "HEADQUARTERS",
            "address_line_1": "123 Market Street",
            "address_line_2": "Floor 25",
            "city": "San Francisco",
            "state_province": "California",
            "country": "United States",
            "postal_code": "94105",
            "timezone": "America/Los_Angeles",
            "capacity": 500,
            "is_headquarters": True,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": True,
            "wifi_available": True
        },
        {
            "name": "new_york_office",
            "display_name": "New York Office",
            "description": "East Coast operations and sales center",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "456 Fifth Avenue",
            "address_line_2": "Suite 2000",
            "city": "New York",
            "state_province": "New York",
            "country": "United States", 
            "postal_code": "10018",
            "timezone": "America/New_York",
            "capacity": 200,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": False,
            "has_cafeteria": True,
            "wifi_available": True
        },
        {
            "name": "austin_office",
            "display_name": "Austin Office",
            "description": "Engineering and product development center",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "789 Congress Avenue",
            "address_line_2": "Building C",
            "city": "Austin",
            "state_province": "Texas",
            "country": "United States",
            "postal_code": "78701",
            "timezone": "America/Chicago",
            "capacity": 150,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": False,
            "wifi_available": True
        },
        {
            "name": "toronto_office",
            "display_name": "Toronto Office",
            "description": "Canadian operations and North American support",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "100 King Street West",
            "address_line_2": "Floor 15",
            "city": "Toronto",
            "state_province": "Ontario",
            "country": "Canada",
            "postal_code": "M5X 1C7",
            "timezone": "America/Toronto",
            "capacity": 120,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": True,
            "wifi_available": True
        },
        
        # Europe
        {
            "name": "london_office",
            "display_name": "London Office",
            "description": "European headquarters and EMEA operations",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "25 Bank Street",
            "address_line_2": "Canary Wharf",
            "city": "London",
            "state_province": "England",
            "country": "United Kingdom",
            "postal_code": "E14 5JP",
            "timezone": "Europe/London",
            "capacity": 300,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": False,
            "has_cafeteria": True,
            "wifi_available": True
        },
        {
            "name": "berlin_office",
            "display_name": "Berlin Office", 
            "description": "Central European development and engineering",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "Unter den Linden 77",
            "address_line_2": "3rd Floor",
            "city": "Berlin",
            "state_province": "Berlin",
            "country": "Germany",
            "postal_code": "10117",
            "timezone": "Europe/Berlin",
            "capacity": 180,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": False,
            "wifi_available": True
        },
        {
            "name": "dublin_office",
            "display_name": "Dublin Office",
            "description": "European customer success and support center",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "1 Grand Canal Square",
            "address_line_2": "Dublin Docklands",
            "city": "Dublin",
            "state_province": "Dublin",
            "country": "Ireland",
            "postal_code": "D02 P6X0",
            "timezone": "Europe/Dublin",
            "capacity": 100,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": False,
            "wifi_available": True
        },
        
        # Asia Pacific
        {
            "name": "bangalore_office",
            "display_name": "Bangalore Office",
            "description": "Asia Pacific headquarters and development center",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "Embassy Tech Village",
            "address_line_2": "Block L, Floor 7",
            "city": "Bangalore",
            "state_province": "Karnataka",
            "country": "India",
            "postal_code": "560103",
            "timezone": "Asia/Kolkata",
            "capacity": 400,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": True,
            "wifi_available": True
        },
        {
            "name": "singapore_office",
            "display_name": "Singapore Office",
            "description": "Southeast Asia operations and business development",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "1 Raffles Place",
            "address_line_2": "Tower 2, Level 35",
            "city": "Singapore",
            "state_province": "Singapore",
            "country": "Singapore",
            "postal_code": "048616",
            "timezone": "Asia/Singapore",
            "capacity": 80,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": False,
            "has_cafeteria": True,
            "wifi_available": True
        },
        {
            "name": "tokyo_office",
            "display_name": "Tokyo Office",
            "description": "Japan operations and Asia Pacific sales",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "1-1-1 Shibuya",
            "address_line_2": "Shibuya Sky Building",
            "city": "Tokyo",
            "state_province": "Tokyo",
            "country": "Japan",
            "postal_code": "150-0002",
            "timezone": "Asia/Tokyo",
            "capacity": 60,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": False,
            "has_cafeteria": True,
            "wifi_available": True
        },
        {
            "name": "sydney_office",
            "display_name": "Sydney Office",
            "description": "Australia and New Zealand operations",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "123 Collins Street",
            "address_line_2": "Level 45",
            "city": "Sydney",
            "state_province": "New South Wales",
            "country": "Australia",
            "postal_code": "2000",
            "timezone": "Australia/Sydney",
            "capacity": 70,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": False,
            "wifi_available": True
        },
        
        # Middle East & Africa
        {
            "name": "dubai_office",
            "display_name": "Dubai Office",
            "description": "Middle East and Africa regional center",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "Sheikh Zayed Road",
            "address_line_2": "Emirates Towers, Level 20",
            "city": "Dubai",
            "state_province": "Dubai",
            "country": "United Arab Emirates",
            "postal_code": "00000",
            "timezone": "Asia/Dubai",
            "capacity": 90,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": True,
            "wifi_available": True
        },
        
        # Latin America
        {
            "name": "sao_paulo_office",
            "display_name": "São Paulo Office",
            "description": "Latin America operations and development",
            "location_type": "BRANCH_OFFICE",
            "address_line_1": "Avenida Paulista 1000",
            "address_line_2": "Conjunto 101",
            "city": "São Paulo",
            "state_province": "São Paulo",
            "country": "Brazil",
            "postal_code": "01310-100",
            "timezone": "America/Sao_Paulo",
            "capacity": 110,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": True,
            "has_cafeteria": True,
            "wifi_available": True
        },
        
        # Remote/Virtual Locations
        {
            "name": "remote_global",
            "display_name": "Remote - Global",
            "description": "Virtual location for fully remote employees worldwide",
            "location_type": "HOME_OFFICE",
            "address_line_1": "Remote Work Location",
            "city": "Global",
            "country": "Remote",
            "timezone": "UTC",
            "capacity": 999,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": False,
            "has_cafeteria": False,
            "wifi_available": True
        },
        {
            "name": "coworking_spaces",
            "display_name": "Co-working Spaces",
            "description": "Flexible co-working arrangements globally",
            "location_type": "REMOTE_OFFICE",
            "address_line_1": "Various Co-working Locations",
            "city": "Multiple",
            "country": "Global",
            "timezone": "UTC",
            "capacity": 200,
            "is_headquarters": False,
            "is_active": True,
            "has_parking": False,
            "has_cafeteria": False,
            "wifi_available": True
        }
    ]
    
    async with AsyncSessionLocal() as session:
        print("🌍 Creating Global Location Structure")
        print("=" * 50)
        
        # Get country mappings
        countries_result = await session.execute(select(Country))
        countries = {country.name: country.id for country in countries_result.scalars().all()}
        
        created_locations = []
        
        for loc_data in locations_data:
            # Check if location already exists
            existing_loc = await session.execute(
                select(Location).where(Location.name == loc_data["name"])
            )
            if existing_loc.scalar_one_or_none():
                print(f"  ⏭️  Location {loc_data['display_name']} already exists")
                continue
            
            try:
                # Get country ID
                country_name = loc_data["country"]
                if country_name not in countries:
                    print(f"  ❌ Country {country_name} not found for {loc_data['display_name']}")
                    continue
                
                # Create location
                location = Location(
                    id=uuid4(),
                    name=loc_data["display_name"],
                    location_code=loc_data["name"].upper(),
                    location_type=loc_data["location_type"],
                    address_line1=loc_data["address_line_1"],
                    address_line2=loc_data.get("address_line_2"),
                    city=loc_data["city"],
                    state=loc_data.get("state_province", loc_data["city"]),
                    postal_code=loc_data.get("postal_code", "00000"),
                    country_id=countries[country_name],
                    timezone=loc_data["timezone"],
                    capacity=loc_data["capacity"],
                    is_active=loc_data["is_active"],
                    created_at=datetime.utcnow()
                )
                
                session.add(location)
                created_locations.append((loc_data["display_name"], loc_data["country"], loc_data["location_type"]))
                
                print(f"  ✅ Created: {loc_data['display_name']} ({loc_data['country']}) - {loc_data['location_type']}")
                
            except Exception as e:
                print(f"  ❌ Failed to create {loc_data['display_name']}: {str(e)[:100]}...")
        
        await session.commit()
        
        # Final summary
        from sqlalchemy import func
        total_locations = await session.scalar(select(func.count(Location.id)))
        
        print(f"\n🎉 Location Creation Complete!")
        print(f"📊 Summary:")
        print(f"   - Created {len(created_locations)} new locations")
        print(f"   - Total locations in system: {total_locations}")
        
        # Group by regions
        regions = {
            "North America": ["United States", "Canada"],
            "Europe": ["United Kingdom", "Germany", "Ireland"],
            "Asia Pacific": ["India", "Singapore", "Japan", "Australia"],
            "Middle East & Africa": ["United Arab Emirates"],
            "Latin America": ["Brazil"],
            "Virtual": ["Remote", "Global"]
        }
        
        print(f"\n🌍 Locations by Region:")
        for region, countries in regions.items():
            matching_locs = [loc for loc in created_locations if loc[1] in countries]
            if matching_locs:
                print(f"   🗺️  {region}: {len(matching_locs)} locations")
                for loc_name, country, loc_type in matching_locs:
                    print(f"      - {loc_name} ({loc_type})")
        
        # Location types summary
        print(f"\n🏢 Location Types:")
        location_types = {}
        for _, _, loc_type in created_locations:
            location_types[loc_type] = location_types.get(loc_type, 0) + 1
        
        for loc_type, count in location_types.items():
            print(f"   📍 {loc_type}: {count} locations")

if __name__ == "__main__":
    asyncio.run(create_locations())