"""Seed national holidays for 2025"""

import asyncio
from datetime import date
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession

from seeds.scripts.base_seeder import BaseSeeder, run_seeder_sync
from src.models.leave import Holiday, HolidayType


class Holidays2025Seeder(BaseSeeder):
    """Seeder for 2025 national holidays"""
    
    @property
    def name(self) -> str:
        return "2025 National Holidays"
    
    @property
    def model_class(self):
        return Holiday
    
    def get_unique_constraint_fields(self) -> List[str]:
        return ["name", "holiday_date"]
    
    async def get_seed_data(self) -> List[Dict[str, Any]]:
        """Return major Indian national holidays for 2025"""
        return [
            {
                "name": "New Year's Day",
                "description": "First day of the Gregorian calendar year",
                "holiday_date": date(2025, 1, 1),
                "type": HolidayType.ALL,
                "location_id": None,  # Company-wide holiday
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Republic Day",
                "description": "Celebration of the Indian Constitution coming into effect",
                "holiday_date": date(2025, 1, 26),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Holi",
                "description": "Festival of Colors",
                "holiday_date": date(2025, 3, 14),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Good Friday",
                "description": "Christian commemoration of the crucifixion of Jesus",
                "holiday_date": date(2025, 4, 18),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Ram Navami",
                "description": "Hindu festival celebrating the birth of Lord Rama",
                "holiday_date": date(2025, 4, 6),
                "type": HolidayType.OPTIONAL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Independence Day",
                "description": "Celebration of India's independence from British rule",
                "holiday_date": date(2025, 8, 15),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Gandhi Jayanti",
                "description": "Birthday of Mahatma Gandhi, Father of the Nation",
                "holiday_date": date(2025, 10, 2),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Dussehra",
                "description": "Hindu festival celebrating the victory of good over evil",
                "holiday_date": date(2025, 10, 2),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Karva Chauth",
                "description": "Hindu festival of marital devotion",
                "holiday_date": date(2025, 10, 20),
                "type": HolidayType.OPTIONAL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Diwali",
                "description": "Festival of Lights",
                "holiday_date": date(2025, 10, 20),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Govardhan Puja",
                "description": "Hindu festival celebrating Lord Krishna lifting Govardhan Hill",
                "holiday_date": date(2025, 10, 21),
                "type": HolidayType.OPTIONAL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Bhai Dooj",
                "description": "Hindu festival celebrating the bond between brothers and sisters",
                "holiday_date": date(2025, 10, 22),
                "type": HolidayType.OPTIONAL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Guru Nanak Jayanti",
                "description": "Birthday of Guru Nanak, founder of Sikhism",
                "holiday_date": date(2025, 11, 15),
                "type": HolidayType.OPTIONAL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            },
            {
                "name": "Christmas Day",
                "description": "Christian celebration of the birth of Jesus Christ",
                "holiday_date": date(2025, 12, 25),
                "type": HolidayType.ALL,
                "location_id": None,
                "is_active": True,
                "is_recurring": True
            }
        ]
    
    def prepare_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare holiday record for insertion"""
        # Use the base preparation
        prepared_data = super().prepare_record(data)
        
        # Use holiday_id instead of id for Holiday model
        if 'id' in prepared_data:
            prepared_data['holiday_id'] = prepared_data.pop('id')
        
        return prepared_data


async def main():
    """Run the holidays seeder"""
    seeder = Holidays2025Seeder()
    await seeder.seed()


if __name__ == "__main__":
    print("🎉 Seeding 2025 National Holidays...")
    run_seeder_sync(Holidays2025Seeder)
    print("✅ Holidays seeding completed!")