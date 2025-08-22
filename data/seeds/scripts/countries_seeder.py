"""Countries seeder script"""

import sys
import asyncio
from pathlib import Path
from typing import List, Dict, Any

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from seeds.scripts.base_seeder import BaseSeeder, run_seeder_sync
from seeds.data.countries import COUNTRIES_DATA
from src.models.country import Country


class CountriesSeeder(BaseSeeder):
    """Seeder for countries table"""
    
    @property
    def name(self) -> str:
        return "Countries"
    
    @property
    def model_class(self):
        return Country
    
    async def get_seed_data(self) -> List[Dict[str, Any]]:
        """Return countries data"""
        return COUNTRIES_DATA
    
    def get_unique_constraint_fields(self) -> List[str]:
        """Countries are unique by ISO codes"""
        return ["iso_code_2", "iso_code_3"]
    
    def prepare_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare country record for insertion"""
        # Call parent preparation
        data = super().prepare_record(data)
        
        # Ensure all countries are active by default
        data['is_active'] = True
        
        # Remove created_by as it should be null for initial seed data
        data.pop('created_by', None)
        
        return data


async def main():
    """Run the countries seeder"""
    seeder = CountriesSeeder()
    result = await seeder.seed()
    
    print("\n📊 Seeding Summary:")
    print(f"   Total countries processed: {result['total']}")
    print(f"   New countries added: {result['created']}")
    print(f"   Countries skipped (already exist): {result['skipped']}")


if __name__ == "__main__":
    # Can be run directly: python seeds/scripts/countries_seeder.py
    asyncio.run(main())