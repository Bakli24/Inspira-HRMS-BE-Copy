import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, date
from uuid import UUID, uuid4
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import Result
from typing import List, Optional

class TestServiceTemplate:
    """Base test class for services"""
    
    @pytest.fixture
    def mock_db(self):
        """Mock database session"""
        db = AsyncMock(spec=AsyncSession)
        db.execute = AsyncMock()
        db.commit = AsyncMock()
        db.rollback = AsyncMock()
        db.refresh = AsyncMock()
        db.flush = AsyncMock()
        db.add = Mock()
        db.delete = Mock()
        return db
    
    @pytest.fixture
    def sample_uuid(self):
        """Generate sample UUID"""
        return uuid4()
    
    @pytest.fixture
    def sample_employee(self, sample_uuid):
        """Sample employee data"""
        return {
            "id": sample_uuid,
            "employee_id": "EMP001",
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@company.com",
            "is_active": True,
            "created_at": datetime.now(),
            "updated_at": datetime.now()
        }
    
    @pytest.fixture
    def sample_leave_request(self, sample_uuid):
        """Sample leave request data"""
        return {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "leave_type": "ANNUAL",
            "start_date": date.today(),
            "end_date": date.today(),
            "reason": "Personal work",
            "status": "PENDING"
        }
    
    @pytest.fixture
    def sample_attendance_record(self, sample_uuid):
        """Sample attendance record data"""
        return {
            "id": sample_uuid,
            "employee_id": sample_uuid,
            "attendance_date": date.today(),
            "punch_in": datetime.now(),
            "punch_out": None,
            "total_hours": 0.0,
            "attendance_status": "PRESENT"
        }
    
    def create_mock_result(self, return_value):
        """Create mock SQLAlchemy result"""
        mock_result = Mock(spec=Result)
        mock_result.scalar_one_or_none.return_value = return_value
        mock_result.scalars.return_value.all.return_value = return_value if isinstance(return_value, list) else [return_value]
        mock_result.scalar.return_value = return_value if not isinstance(return_value, list) else len(return_value)
        return mock_result
    
    def setup_mock_query_result(self, mock_db, return_value):
        """Setup mock database query to return specific value"""
        mock_result = self.create_mock_result(return_value)
        mock_db.execute.return_value = mock_result
        return mock_result


# Template for specific service tests
class TestAttendanceProcessingServiceTemplate(TestServiceTemplate):
    """Template for AttendanceProcessingService tests"""
    
    @pytest.fixture
    def attendance_service(self, mock_db):
        """Override this fixture in actual test"""
        # from src.services.attendance_processing_service import AttendanceProcessingService
        # return AttendanceProcessingService(mock_db)
        pass
    
    async def test_process_punch_in_success(self, attendance_service, sample_employee, mock_db):
        """Test successful punch in"""
        # Arrange
        punch_data = {
            "employee_id": sample_employee["id"],
            "punch_time": datetime.now(),
            "location": {"lat": 28.6139, "lon": 77.2090}
        }
        
        # Setup mocks
        self.setup_mock_query_result(mock_db, sample_employee)
        
        # Act
        result = await attendance_service.process_punch_in(punch_data)
        
        # Assert
        assert result is not None
        mock_db.commit.assert_called_once()
    
    async def test_process_punch_in_invalid_employee(self, attendance_service, mock_db):
        """Test punch in with invalid employee ID"""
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
            await attendance_service.process_punch_in(punch_data)
    
    async def test_calculate_work_hours(self, attendance_service):
        """Test work hours calculation"""
        # Arrange
        start_time = datetime(2024, 1, 1, 9, 0)
        end_time = datetime(2024, 1, 1, 18, 0)
        
        # Act
        hours = await attendance_service.calculate_work_hours(start_time, end_time)
        
        # Assert
        assert hours == 9.0
    
    async def test_validate_punch_location_valid(self, attendance_service):
        """Test location validation - valid location"""
        # Arrange
        punch_location = {"lat": 28.6139, "lon": 77.2090}
        office_location = {"lat": 28.6139, "lon": 77.2090}
        
        # Act
        is_valid = await attendance_service.validate_location(
            punch_location, 
            office_location, 
            radius_meters=100
        )
        
        # Assert
        assert is_valid is True
    
    async def test_validate_punch_location_invalid(self, attendance_service):
        """Test location validation - invalid location"""
        # Arrange
        punch_location = {"lat": 28.7041, "lon": 77.1025}  # Different location
        office_location = {"lat": 28.6139, "lon": 77.2090}
        
        # Act
        is_valid = await attendance_service.validate_location(
            punch_location, 
            office_location, 
            radius_meters=100
        )
        
        # Assert
        assert is_valid is False


class TestLeaveServiceTemplate(TestServiceTemplate):
    """Template for LeaveService tests"""
    
    @pytest.fixture
    def leave_service(self, mock_db):
        """Override this fixture in actual test"""
        # from src.services.leave_service import LeaveService
        # return LeaveService(mock_db)
        pass
    
    async def test_create_leave_request_success(self, leave_service, sample_leave_request, mock_db):
        """Test successful leave request creation"""
        # Arrange
        self.setup_mock_query_result(mock_db, sample_leave_request)
        
        # Act
        result = await leave_service.create_leave_request(sample_leave_request)
        
        # Assert
        assert result is not None
        assert result["status"] == "PENDING"
        mock_db.commit.assert_called_once()
    
    async def test_calculate_leave_balance(self, leave_service, sample_uuid):
        """Test leave balance calculation"""
        # Arrange
        employee_id = sample_uuid
        year = 2024
        leave_type = "ANNUAL"
        
        # Mock balance data
        mock_balance = {"available": 20.0, "used": 5.0, "remaining": 15.0}
        self.setup_mock_query_result(mock_db, mock_balance)
        
        # Act
        balance = await leave_service.calculate_leave_balance(employee_id, year, leave_type)
        
        # Assert
        assert balance["remaining"] == 15.0
        assert balance["available"] == 20.0
    
    async def test_validate_leave_dates_invalid_range(self, leave_service):
        """Test leave date validation - invalid range"""
        # Arrange
        start_date = date(2024, 1, 10)
        end_date = date(2024, 1, 5)  # End before start
        
        # Act & Assert
        with pytest.raises(ValueError, match="Start date must be before or equal to end date"):
            await leave_service.validate_leave_dates(start_date, end_date)


class TestCompOffServiceTemplate(TestServiceTemplate):
    """Template for CompOffService tests"""
    
    @pytest.fixture
    def compoff_service(self, mock_db):
        """Override this fixture in actual test"""
        # from src.services.compoff_service import CompOffService
        # return CompOffService(mock_db)
        pass
    
    async def test_calculate_compoff_credits(self, compoff_service, sample_uuid):
        """Test comp-off credits calculation"""
        # Arrange
        employee_id = sample_uuid
        work_date = date.today()
        hours_worked = 8.0
        
        # Act
        credits = await compoff_service.calculate_compoff_credits(
            employee_id, work_date, hours_worked
        )
        
        # Assert
        assert credits >= 0.0
        assert credits <= 1.0  # Max 1 credit per day
    
    async def test_redeem_compoff_insufficient_balance(self, compoff_service, sample_uuid, mock_db):
        """Test comp-off redemption with insufficient balance"""
        # Arrange
        employee_id = sample_uuid
        redemption_date = date.today()
        
        # Mock insufficient balance
        self.setup_mock_query_result(mock_db, {"available_credits": 0.0})
        
        # Act & Assert
        with pytest.raises(ValueError, match="Insufficient comp-off balance"):
            await compoff_service.redeem_compoff(employee_id, redemption_date)


# Usage example in actual test files:
"""
# tests/test_attendance_processing_service.py

from tests.templates.test_service_template import TestAttendanceProcessingServiceTemplate
from src.services.attendance_processing_service import AttendanceProcessingService

class TestAttendanceProcessingService(TestAttendanceProcessingServiceTemplate):
    
    @pytest.fixture
    def attendance_service(self, mock_db):
        return AttendanceProcessingService(mock_db)
    
    # All template test methods are automatically available
    # Add service-specific tests here if needed
    
    async def test_overtime_calculation(self, attendance_service):
        # Service-specific test
        pass
"""