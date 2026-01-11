import pytest
from datetime import date
from unittest.mock import MagicMock
from src.services.group_mediclaim_policy_service import GroupMediclaimPolicyService
from src.services.group_term_insurance_service import GroupTermInsuranceService

@pytest.mark.asyncio
async def test_mediclaim_nominee_limit():
    db = MagicMock()
    service = GroupMediclaimPolicyService(db)
    
    # Test with 5 nominees (should pass)
    nominees_5 = [
        {"dependant_name": f"Nominee {i}", "relation": "Child", "date_of_birth": date(2000, 1, 1), "gender": "Male"}
        for i in range(5)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_5)
    assert is_valid is True
    assert len(errors) == 0
    
    # Test with 6 nominees (should fail)
    nominees_6 = [
        {"dependant_name": f"Nominee {i}", "relation": "Child", "date_of_birth": date(2000, 1, 1), "gender": "Male"}
        for i in range(6)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_6)
    assert is_valid is False
    assert "Maximum 5 dependents allowed." in errors

@pytest.mark.asyncio
async def test_term_insurance_nominee_limit():
    db = MagicMock()
    service = GroupTermInsuranceService(db)
    
    # Test with 5 nominees summing to 100% (should pass)
    nominees_5 = [
        {
            "dependant_name": f"Nominee {i}", 
            "relation": "Child", 
            "date_of_birth": date(2000, 1, 1), 
            "gender": "Male",
            "nominee_percentage": 20
        }
        for i in range(5)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_5)
    assert is_valid is True
    assert len(errors) == 0
    
    # Test with 6 nominees (should fail)
    nominees_6 = [
        {
            "dependant_name": f"Nominee {i}", 
            "relation": "Child", 
            "date_of_birth": date(2000, 1, 1), 
            "gender": "Male",
            "nominee_percentage": 10 # Total 60, but limit check is first
        }
        for i in range(6)
    ]
    is_valid, errors = await service.validate_nominees_data(nominees_6)
    assert is_valid is False
    assert "Maximum 5 dependents allowed." in errors

    # Test that children have NO specific limit now (3 children should pass if total <= 5)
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
    assert is_valid is True
    assert len(errors) == 0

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
