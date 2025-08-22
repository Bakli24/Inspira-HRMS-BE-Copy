import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.data_retention_service import DataRetentionService
from datetime import date, datetime, timedelta
from uuid import uuid4

class TestDataRetentionService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        return DataRetentionService(mock_db)
    
    async def test_archive_old_records(self, service, mock_db):
        # Arrange
        cutoff_date = date.today() - timedelta(days=365)
        
        # Mock old records to be archived
        old_records = [
            {"id": uuid4(), "created_at": cutoff_date - timedelta(days=30)},
            {"id": uuid4(), "created_at": cutoff_date - timedelta(days=60)}
        ]
        
        self.setup_mock_query_result(mock_db, old_records)
        
        # Act
        result = await service.archive_old_records("audit_logs", cutoff_date)
        
        # Assert
        assert result["archived_count"] == 2
        mock_db.commit.assert_called_once()

    async def test_delete_expired_data(self, service, mock_db):
        # Arrange
        retention_days = 2555  # 7 years
        cutoff_date = date.today() - timedelta(days=retention_days)
        
        # Mock expired records
        expired_records = [{"id": uuid4(), "created_at": cutoff_date - timedelta(days=1)}]
        self.setup_mock_query_result(mock_db, expired_records)
        
        # Act
        result = await service.delete_expired_data("old_logs", retention_days)
        
        # Assert
        assert result["deleted_count"] == 1
        mock_db.commit.assert_called_once()

    async def test_anonymize_personal_data(self, service, sample_uuid, mock_db):
        # Arrange
        employee_data = {
            "id": sample_uuid,
            "email": "john.doe@company.com",
            "phone": "1234567890",
            "first_name": "John",
            "last_name": "Doe"
        }
        
        self.setup_mock_query_result(mock_db, employee_data)
        
        # Act
        result = await service.anonymize_personal_data(sample_uuid)
        
        # Assert
        assert result is not None
        mock_db.commit.assert_called_once()

    async def test_cleanup_temporary_files(self, service, mock_db):
        # Arrange
        retention_hours = 24
        
        # Mock temporary files
        temp_files = [
            {"id": uuid4(), "file_path": "/tmp/file1.tmp", "created_at": datetime.now() - timedelta(hours=25)},
            {"id": uuid4(), "file_path": "/tmp/file2.tmp", "created_at": datetime.now() - timedelta(hours=30)}
        ]
        
        self.setup_mock_query_result(mock_db, temp_files)
        
        # Act
        result = await service.cleanup_temporary_files(retention_hours)
        
        # Assert
        assert result["cleaned_count"] == 2

    async def test_generate_retention_report(self, service, mock_db):
        # Arrange
        report_data = {
            "total_records": 1000,
            "archived_records": 100,
            "deleted_records": 50,
            "anonymized_records": 25
        }
        
        self.setup_mock_query_result(mock_db, report_data)
        
        # Act
        result = await service.generate_retention_report()
        
        # Assert
        assert result is not None
        assert result["total_records"] == 1000
        assert result["archived_records"] == 100

    async def test_validate_retention_policy(self, service):
        # Test retention policy validation
        policy = {
            "table_name": "audit_logs",
            "retention_days": 365,
            "archive_after_days": 90
        }
        
        is_valid = await service.validate_retention_policy(policy)
        
        assert is_valid is True

    async def test_validate_retention_policy_invalid(self, service):
        # Test invalid retention policy
        policy = {
            "table_name": "audit_logs",
            "retention_days": 30,  # Less than archive days
            "archive_after_days": 90
        }
        
        is_valid = await service.validate_retention_policy(policy)
        
        assert is_valid is False

    async def test_schedule_retention_task(self, service, mock_db):
        # Arrange
        task_config = {
            "task_name": "daily_cleanup",
            "schedule": "0 2 * * *",  # Daily at 2 AM
            "retention_days": 365
        }
        
        expected_task = {"id": uuid4(), "status": "scheduled"}
        self.setup_mock_query_result(mock_db, expected_task)
        
        # Act
        result = await service.schedule_retention_task(task_config)
        
        # Assert
        assert result is not None
        assert result["status"] == "scheduled"
        mock_db.commit.assert_called_once()