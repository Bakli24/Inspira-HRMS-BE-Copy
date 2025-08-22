import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.compoff_service import CompoffService
from datetime import date, datetime
from uuid import uuid4
from decimal import Decimal

class TestCompoffService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        return CompoffService(mock_db)
    
    async def test_create_compoff_credit_request(self, service, sample_uuid, mock_db):
        # Arrange
        request_data = {
            "employee_id": sample_uuid,
            "work_date": date.today(),
            "hours_worked": Decimal("8.0"),
            "reason": "Weekend work"
        }
        
        expected_request = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "work_date": date.today(),
            "status": "pending",
            "credits_earned": Decimal("1.0")
        }
        
        self.setup_mock_query_result(mock_db, expected_request)
        
        # Act
        result = await service.create_compoff_credit_request(request_data)
        
        # Assert
        assert result is not None
        assert result["employee_id"] == sample_uuid
        assert result["status"] == "pending"
        mock_db.commit.assert_called_once()

    async def test_calculate_compoff_credits_weekend(self, service, sample_uuid):
        # Test weekend work credit calculation
        work_date = date(2024, 1, 6)  # Saturday
        hours_worked = Decimal("8.0")
        
        credits = await service.calculate_compoff_credits(
            sample_uuid, work_date, hours_worked
        )
        
        assert credits == Decimal("1.0")  # Full day credit for weekend

    async def test_calculate_compoff_credits_overtime(self, service, sample_uuid):
        # Test overtime work credit calculation
        work_date = date(2024, 1, 8)  # Monday
        hours_worked = Decimal("10.0")  # 2 hours overtime
        
        credits = await service.calculate_compoff_credits(
            sample_uuid, work_date, hours_worked
        )
        
        assert credits == Decimal("0.25")  # 2 hours overtime = 0.25 credit

    async def test_redeem_compoff_sufficient_balance(self, service, sample_uuid, mock_db):
        # Arrange
        redemption_data = {
            "employee_id": sample_uuid,
            "redemption_date": date.today(),
            "credits_to_redeem": Decimal("1.0")
        }
        
        # Mock sufficient balance
        balance_data = {"available_credits": Decimal("2.0")}
        self.setup_mock_query_result(mock_db, balance_data)
        
        # Act
        result = await service.redeem_compoff(
            sample_uuid, 
            redemption_data["redemption_date"],
            redemption_data["credits_to_redeem"]
        )
        
        # Assert
        assert result is not None
        mock_db.commit.assert_called_once()

    async def test_redeem_compoff_insufficient_balance(self, service, sample_uuid, mock_db):
        # Arrange
        redemption_date = date.today()
        credits_to_redeem = Decimal("2.0")
        
        # Mock insufficient balance
        balance_data = {"available_credits": Decimal("0.5")}
        self.setup_mock_query_result(mock_db, balance_data)
        
        # Act & Assert
        with pytest.raises(ValueError, match="Insufficient comp-off balance"):
            await service.redeem_compoff(sample_uuid, redemption_date, credits_to_redeem)

    async def test_get_employee_compoff_balance(self, service, sample_uuid, mock_db):
        # Arrange
        balance_data = {
            "total_earned": Decimal("5.0"),
            "total_used": Decimal("2.0"),
            "available_credits": Decimal("3.0"),
            "expiring_soon": Decimal("1.0")
        }
        
        self.setup_mock_query_result(mock_db, balance_data)
        
        # Act
        result = await service.get_employee_compoff_balance(sample_uuid)
        
        # Assert
        assert result is not None
        assert result["available_credits"] == Decimal("3.0")
        assert result["total_earned"] == Decimal("5.0")
        assert result["total_used"] == Decimal("2.0")

    async def test_validate_compoff_eligibility_valid(self, service, sample_uuid):
        # Test eligibility for weekend work
        work_date = date(2024, 1, 6)  # Saturday
        hours_worked = Decimal("8.0")
        
        is_eligible = await service.validate_compoff_eligibility(
            sample_uuid, work_date, hours_worked
        )
        
        assert is_eligible is True

    async def test_validate_compoff_eligibility_invalid(self, service, sample_uuid):
        # Test ineligibility for regular weekday work
        work_date = date(2024, 1, 8)  # Monday
        hours_worked = Decimal("8.0")  # Regular hours
        
        is_eligible = await service.validate_compoff_eligibility(
            sample_uuid, work_date, hours_worked
        )
        
        assert is_eligible is False