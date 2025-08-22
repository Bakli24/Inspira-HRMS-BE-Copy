import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.attendance_processing_service import AttendanceProcessingService
from datetime import datetime, date
from uuid import uuid4

class TestAttendanceProcessingService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        return AttendanceProcessingService(mock_db)
    
    async def test_process_punch_in_success(self, service, sample_employee, mock_db):
        # Arrange
        punch_data = {
            "employee_id": sample_employee["id"],
            "punch_time": datetime.now(),
            "location": {"lat": 28.6139, "lon": 77.2090}
        }
        self.setup_mock_query_result(mock_db, sample_employee)
        
        # Act
        result = await service.process_punch_in(punch_data)
        
        # Assert
        assert result is not None
        mock_db.commit.assert_called_once()
    
    async def test_calculate_work_hours(self, service):
        start = datetime(2024, 1, 1, 9, 0)
        end = datetime(2024, 1, 1, 18, 0)
        
        hours = await service.calculate_work_hours(start, end)
        
        assert hours == 9.0

    async def test_process_punch_in_invalid_employee(self, service, mock_db):
        # Arrange
        punch_data = {
            "employee_id": uuid4(),
            "punch_time": datetime.now(),
            "location": {"lat": 28.6139, "lon": 77.2090}
        }
        
        # Setup mocks - return None for employee not found
        self.setup_mock_query_result(mock_db, None)
        
        # Act & Assert
        with pytest.raises(ValueError, match="Employee not found"):
            await service.process_punch_in(punch_data)

    async def test_validate_punch_location_valid(self, service):
        # Arrange
        punch_location = {"lat": 28.6139, "lon": 77.2090}
        office_location = {"lat": 28.6139, "lon": 77.2090}
        
        # Act
        is_valid = await service.validate_location(
            punch_location, 
            office_location, 
            radius_meters=100
        )
        
        # Assert
        assert is_valid is True

    async def test_validate_punch_location_invalid(self, service):
        # Arrange
        punch_location = {"lat": 28.7041, "lon": 77.1025}  # Different location
        office_location = {"lat": 28.6139, "lon": 77.2090}
        
        # Act
        is_valid = await service.validate_location(
            punch_location, 
            office_location, 
            radius_meters=100
        )
        
        # Assert
        assert is_valid is False