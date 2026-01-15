import pytest
import asyncio
from datetime import date
from unittest.mock import MagicMock
from src.services.group_term_insurance_service import GroupTermInsuranceService

@pytest.mark.asyncio
async def test_debug_errors():
    db = MagicMock()
    service = GroupTermInsuranceService(db)
    
    nominees_3_children = [
        {
            "dependant_name": f"Child {i}", 
            "relation": "Child", 
            "date_of_birth": date(2010 + i, 1, 1), 
            "gender": "Male",
            "nominee_percentage": 33.33 if i < 2 else 33.34
        }
        for i in range(3)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_3_children)
    print(f"\nDEBUG: is_valid={is_valid}")
    print(f"DEBUG: errors={errors}")
