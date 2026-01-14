import pytest
from datetime import date
from unittest.mock import MagicMock
from src.services.group_mediclaim_policy_service import GroupMediclaimPolicyService
from src.services.group_term_insurance_service import GroupTermInsuranceService

@pytest.mark.asyncio
async def test_mediclaim_nominee_limit():
    db = MagicMock()
    service = GroupMediclaimPolicyService(db)
    
    # Test with 2 children (should pass)
    nominees_2 = [
        {"dependant_name": f"Nominee {i}", "relation": "Child", "date_of_birth": date(2000, 1, 1), "gender": "Male"}
        for i in range(2)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_2)
    assert is_valid is True
    assert len(errors) == 0
    
    # Test with 3 children (should fail)
    nominees_3 = [
        {"dependant_name": f"Nominee {i}", "relation": "Child", "date_of_birth": date(2000, 1, 1), "gender": "Male"}
        for i in range(3)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_3)
    assert is_valid is False
    assert "Maximum 2 Children allowed." in errors

@pytest.mark.asyncio
async def test_term_insurance_nominee_limit():
    db = MagicMock()
    service = GroupTermInsuranceService(db)
    
    # Test with 2 children summing to 100% (should pass)
    nominees_2 = [
        {
            "dependant_name": f"Nominee {i}", 
            "relation": "Child", 
            "date_of_birth": date(2000, 1, 1), 
            "gender": "Male",
            "nominee_percentage": 50
        }
        for i in range(2)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_2)
    assert is_valid is True
    assert len(errors) == 0
    
    # Test with 3 children (should fail)
    nominees_3 = [
        {
            "dependant_name": f"Nominee {i}", 
            "relation": "Child", 
            "date_of_birth": date(2000, 1, 1), 
            "gender": "Male",
            "nominee_percentage": 33.33 if i < 2 else 33.34
        }
        for i in range(3)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_3)
    assert is_valid is False
    assert "Maximum 2 Children allowed." in errors

    # Test that percentage must be 100%
    nominees_low_percentage = [
        {
            "dependant_name": "Nominee 1", 
            "relation": "Child", 
            "date_of_birth": date(2000, 1, 1), 
            "gender": "Male",
            "nominee_percentage": 50
        }
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_low_percentage)
    assert is_valid is False
    assert any("Total nominee percentage must equal 100%" in err for err in errors)
