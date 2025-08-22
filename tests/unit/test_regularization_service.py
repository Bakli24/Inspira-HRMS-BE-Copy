import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.regularization_service import RegularizationService
from datetime import date, datetime
from uuid import uuid4

class TestRegularizationService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        return RegularizationService(mock_db)
    
    async def test_create_regularization_request(self, service, sample_uuid, mock_db):
        # Test regularization request creation
        request_data = {
            "employee_id": sample_uuid,
            "date": "2024-01-01",
            "reason": "Forgot to punch out"
        }
        
        self.setup_mock_query_result(mock_db, {"id": sample_uuid, "status": "pending"})
        
        result = await service.create_regularization(request_data)
        
        assert result is not None
        assert result["status"] == "pending"

    async def test_approve_regularization_request(self, service, sample_uuid, mock_db):
        # Test regularization approval
        regularization_data = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "status": "pending",
            "reason": "Forgot to punch out"
        }
        
        self.setup_mock_query_result(mock_db, regularization_data)
        
        result = await service.approve_regularization(sample_uuid, sample_uuid)
        
        assert result is not None
        mock_db.commit.assert_called_once()

    async def test_reject_regularization_request(self, service, sample_uuid, mock_db):
        # Test regularization rejection
        regularization_data = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "status": "pending",
            "reason": "Forgot to punch out"
        }
        
        self.setup_mock_query_result(mock_db, regularization_data)
        
        result = await service.reject_regularization(
            sample_uuid, 
            sample_uuid, 
            rejection_reason="Invalid request"
        )
        
        assert result is not None
        mock_db.commit.assert_called_once()

    async def test_get_employee_regularizations(self, service, sample_uuid, mock_db):
        # Test getting employee regularizations
        regularizations = [
            {"id": sample_uuid, "status": "approved", "date": date.today()},
            {"id": uuid4(), "status": "pending", "date": date.today()}
        ]
        
        self.setup_mock_query_result(mock_db, regularizations)
        
        result = await service.get_employee_regularizations(sample_uuid)
        
        assert len(result) == 2
        assert result[0]["status"] == "approved"

    async def test_validate_regularization_date(self, service):
        # Test date validation
        valid_date = date.today()
        future_date = date(2025, 12, 31)
        
        # Valid date should pass
        is_valid = await service.validate_regularization_date(valid_date)
        assert is_valid is True
        
        # Future date should fail
        is_valid = await service.validate_regularization_date(future_date)
        assert is_valid is False