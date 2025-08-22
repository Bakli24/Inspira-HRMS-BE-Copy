import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.audit_service import AuditService
from src.core.enums import AuditActionEnum, ModuleEnum
from datetime import datetime
from uuid import uuid4
from unittest.mock import Mock

class TestAuditService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        return AuditService(mock_db)
    
    async def test_log_action_success(self, service, sample_uuid, mock_db):
        # Arrange
        audit_data = {
            "employee_id": sample_uuid,
            "action": AuditActionEnum.CREATE,
            "module": ModuleEnum.EMPLOYEE_MANAGEMENT,
            "resource_type": "employee",
            "resource_id": str(sample_uuid),
            "result": "SUCCESS"
        }
        
        expected_log = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "action": AuditActionEnum.CREATE,
            "timestamp": datetime.utcnow()
        }
        
        self.setup_mock_query_result(mock_db, expected_log)
        
        # Act
        result = await service.log_action(
            employee_id=audit_data["employee_id"],
            action=audit_data["action"],
            module=audit_data["module"],
            resource_type=audit_data["resource_type"],
            resource_id=audit_data["resource_id"],
            result=audit_data["result"]
        )
        
        # Assert
        assert result is not None
        mock_db.commit.assert_called_once()

    async def test_log_authentication_success(self, service, sample_uuid, mock_db):
        # Arrange
        expected_log = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "action": AuditActionEnum.LOGIN,
            "module": ModuleEnum.AUTHENTICATION
        }
        
        self.setup_mock_query_result(mock_db, expected_log)
        
        # Act
        result = await service.log_authentication(
            employee_id=sample_uuid,
            action=AuditActionEnum.LOGIN,
            result="SUCCESS"
        )
        
        # Assert
        assert result is not None
        assert result["action"] == AuditActionEnum.LOGIN
        assert result["module"] == ModuleEnum.AUTHENTICATION

    async def test_log_action_invalid_employee_id(self, service, mock_db):
        # Test with invalid employee ID format
        with pytest.raises(ValueError, match="Invalid Employee ID format"):
            await service.log_action(
                employee_id="invalid-uuid",
                action=AuditActionEnum.CREATE,
                result="FAILED"
            )

    async def test_log_permission_check(self, service, sample_uuid, mock_db):
        # Arrange
        expected_log = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "permission_checked": "CREATE_EMPLOYEE"
        }
        
        self.setup_mock_query_result(mock_db, expected_log)
        
        # Act
        result = await service.log_permission_check(
            employee_id=sample_uuid,
            permission="CREATE_EMPLOYEE",
            result="GRANTED",
            module=ModuleEnum.EMPLOYEE_MANAGEMENT
        )
        
        # Assert
        assert result is not None
        assert result["permission_checked"] == "CREATE_EMPLOYEE"

    async def test_log_data_access(self, service, sample_uuid, mock_db):
        # Arrange
        expected_log = {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "action": AuditActionEnum.READ,
            "resource_type": "employee_data"
        }
        
        self.setup_mock_query_result(mock_db, expected_log)
        
        # Act
        result = await service.log_data_access(
            employee_id=sample_uuid,
            resource_type="employee_data",
            resource_id=str(sample_uuid),
            module=ModuleEnum.EMPLOYEE_MANAGEMENT
        )
        
        # Assert
        assert result is not None
        assert result["action"] == AuditActionEnum.READ
        assert result["resource_type"] == "employee_data"