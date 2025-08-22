import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime, date
from uuid import UUID, uuid4
import json

class TestAPITemplate:
    """Base test class for API endpoints"""
    
    @pytest.fixture
    def client(self):
        """Override this fixture in actual test"""
        # from src.main import app
        # return TestClient(app)
        pass
    
    @pytest.fixture
    def auth_headers(self):
        """Mock authentication headers"""
        return {
            "Authorization": "Bearer test-token",
            "Content-Type": "application/json"
        }
    
    @pytest.fixture
    def admin_headers(self):
        """Mock admin authentication headers"""
        return {
            "Authorization": "Bearer admin-token",
            "Content-Type": "application/json",
            "X-User-Role": "admin"
        }
    
    @pytest.fixture
    def sample_employee_data(self):
        """Sample employee data for API tests"""
        return {
            "employee_id": "EMP001",
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@company.com",
            "department": "Engineering",
            "position": "Software Developer",
            "hire_date": "2024-01-01",
            "is_active": True
        }
    
    @pytest.fixture
    def sample_leave_data(self):
        """Sample leave request data for API tests"""
        return {
            "leave_type": "ANNUAL",
            "start_date": "2024-01-15",
            "end_date": "2024-01-16",
            "reason": "Personal work",
            "half_day": False
        }
    
    def assert_success_response(self, response, expected_status=200):
        """Assert successful API response"""
        assert response.status_code == expected_status
        data = response.json()
        assert data["status"] == "success"
        assert "data" in data
        assert "message" in data
        return data
    
    def assert_error_response(self, response, expected_status=400):
        """Assert error API response"""
        assert response.status_code == expected_status
        data = response.json()
        assert "detail" in data or ("status" in data and data["status"] == "error")
        return data
    
    def assert_validation_error(self, response):
        """Assert validation error response"""
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data
        assert isinstance(data["detail"], list)
        return data
    
    def assert_unauthorized(self, response):
        """Assert unauthorized response"""
        assert response.status_code == 401
        return response.json()
    
    def assert_forbidden(self, response):
        """Assert forbidden response"""
        assert response.status_code == 403
        return response.json()
    
    def assert_not_found(self, response):
        """Assert not found response"""
        assert response.status_code == 404
        return response.json()


class TestEmployeeAPITemplate(TestAPITemplate):
    """Template for Employee API tests"""
    
    def test_create_employee_success(self, client, sample_employee_data, auth_headers):
        """Test successful employee creation"""
        # Act
        response = client.post(
            "/api/v1/employees",
            json=sample_employee_data,
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response, 201)
        assert data["data"]["employee_id"] == sample_employee_data["employee_id"]
        assert data["data"]["email"] == sample_employee_data["email"]
    
    def test_create_employee_invalid_data(self, client, auth_headers):
        """Test employee creation with invalid data"""
        # Arrange
        invalid_data = {
            "first_name": "",  # Empty required field
            "email": "invalid-email"  # Invalid email format
        }
        
        # Act
        response = client.post(
            "/api/v1/employees",
            json=invalid_data,
            headers=auth_headers
        )
        
        # Assert
        self.assert_validation_error(response)
    
    def test_create_employee_duplicate_email(self, client, sample_employee_data, auth_headers):
        """Test employee creation with duplicate email"""
        # Arrange - Create employee first
        client.post("/api/v1/employees", json=sample_employee_data, headers=auth_headers)
        
        # Act - Try to create with same email
        response = client.post(
            "/api/v1/employees",
            json=sample_employee_data,
            headers=auth_headers
        )
        
        # Assert
        self.assert_error_response(response, 409)  # Conflict
    
    def test_get_employee_success(self, client, auth_headers):
        """Test successful employee retrieval"""
        # Arrange
        employee_id = str(uuid4())
        
        # Act
        response = client.get(
            f"/api/v1/employees/{employee_id}",
            headers=auth_headers
        )
        
        # Assert (assuming employee exists)
        data = self.assert_success_response(response)
        assert data["data"]["id"] == employee_id
    
    def test_get_employee_not_found(self, client, auth_headers):
        """Test employee retrieval - not found"""
        # Arrange
        non_existent_id = str(uuid4())
        
        # Act
        response = client.get(
            f"/api/v1/employees/{non_existent_id}",
            headers=auth_headers
        )
        
        # Assert
        self.assert_not_found(response)
    
    def test_update_employee_success(self, client, auth_headers):
        """Test successful employee update"""
        # Arrange
        employee_id = str(uuid4())
        update_data = {
            "first_name": "Jane",
            "position": "Senior Developer"
        }
        
        # Act
        response = client.patch(
            f"/api/v1/employees/{employee_id}",
            json=update_data,
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response)
        assert data["data"]["first_name"] == update_data["first_name"]
    
    def test_delete_employee_success(self, client, admin_headers):
        """Test successful employee deletion (soft delete)"""
        # Arrange
        employee_id = str(uuid4())
        
        # Act
        response = client.delete(
            f"/api/v1/employees/{employee_id}",
            headers=admin_headers
        )
        
        # Assert
        self.assert_success_response(response)
    
    def test_delete_employee_insufficient_permissions(self, client, auth_headers):
        """Test employee deletion without admin permissions"""
        # Arrange
        employee_id = str(uuid4())
        
        # Act
        response = client.delete(
            f"/api/v1/employees/{employee_id}",
            headers=auth_headers  # Non-admin headers
        )
        
        # Assert
        self.assert_forbidden(response)
    
    def test_get_employees_list_success(self, client, auth_headers):
        """Test successful employee list retrieval"""
        # Act
        response = client.get(
            "/api/v1/employees?page=1&size=10",
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response)
        assert isinstance(data["data"], list)
        assert "meta" in data
        assert "total" in data["meta"]
        assert "page" in data["meta"]
    
    def test_get_employees_unauthorized(self, client):
        """Test employee list retrieval without authentication"""
        # Act
        response = client.get("/api/v1/employees")
        
        # Assert
        self.assert_unauthorized(response)


class TestLeaveAPITemplate(TestAPITemplate):
    """Template for Leave API tests"""
    
    def test_create_leave_request_success(self, client, sample_leave_data, auth_headers):
        """Test successful leave request creation"""
        # Act
        response = client.post(
            "/api/v1/leave-requests",
            json=sample_leave_data,
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response, 201)
        assert data["data"]["leave_type"] == sample_leave_data["leave_type"]
        assert data["data"]["status"] == "PENDING"
    
    def test_create_leave_request_invalid_dates(self, client, auth_headers):
        """Test leave request creation with invalid date range"""
        # Arrange
        invalid_data = {
            "leave_type": "ANNUAL",
            "start_date": "2024-01-20",
            "end_date": "2024-01-15",  # End before start
            "reason": "Personal work"
        }
        
        # Act
        response = client.post(
            "/api/v1/leave-requests",
            json=invalid_data,
            headers=auth_headers
        )
        
        # Assert
        self.assert_error_response(response, 400)
    
    def test_approve_leave_request_success(self, client, admin_headers):
        """Test successful leave request approval"""
        # Arrange
        request_id = str(uuid4())
        approval_data = {
            "status": "APPROVED",
            "comments": "Approved for personal work"
        }
        
        # Act
        response = client.patch(
            f"/api/v1/leave-requests/{request_id}/status",
            json=approval_data,
            headers=admin_headers
        )
        
        # Assert
        data = self.assert_success_response(response)
        assert data["data"]["status"] == "APPROVED"
    
    def test_get_leave_balance(self, client, auth_headers):
        """Test leave balance retrieval"""
        # Act
        response = client.get(
            "/api/v1/leave-balance?year=2024",
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response)
        assert "ANNUAL" in data["data"]
        assert "SICK" in data["data"]


class TestAttendanceAPITemplate(TestAPITemplate):
    """Template for Attendance API tests"""
    
    def test_punch_in_success(self, client, auth_headers):
        """Test successful punch in"""
        # Arrange
        punch_data = {
            "location": {
                "latitude": 28.6139,
                "longitude": 77.2090
            },
            "timestamp": datetime.now().isoformat()
        }
        
        # Act
        response = client.post(
            "/api/v1/attendance/punch-in",
            json=punch_data,
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response, 201)
        assert data["data"]["punch_type"] == "IN"
    
    def test_punch_out_success(self, client, auth_headers):
        """Test successful punch out"""
        # Arrange
        punch_data = {
            "location": {
                "latitude": 28.6139,
                "longitude": 77.2090
            },
            "timestamp": datetime.now().isoformat()
        }
        
        # Act
        response = client.post(
            "/api/v1/attendance/punch-out",
            json=punch_data,
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response)
        assert data["data"]["punch_type"] == "OUT"
    
    def test_punch_invalid_location(self, client, auth_headers):
        """Test punch with invalid location"""
        # Arrange
        punch_data = {
            "location": {
                "latitude": 0.0,  # Invalid location
                "longitude": 0.0
            },
            "timestamp": datetime.now().isoformat()
        }
        
        # Act
        response = client.post(
            "/api/v1/attendance/punch-in",
            json=punch_data,
            headers=auth_headers
        )
        
        # Assert
        self.assert_error_response(response, 400)
    
    def test_get_attendance_report(self, client, auth_headers):
        """Test attendance report retrieval"""
        # Act
        response = client.get(
            "/api/v1/attendance/report?month=2024-01",
            headers=auth_headers
        )
        
        # Assert
        data = self.assert_success_response(response)
        assert isinstance(data["data"], list)


# Usage example in actual test files:
"""
# tests/test_employee_api.py

from tests.templates.test_api_template import TestEmployeeAPITemplate
from src.main import app
from fastapi.testclient import TestClient

class TestEmployeeAPI(TestEmployeeAPITemplate):
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    # All template test methods are automatically available
    # Add API-specific tests here if needed
    
    def test_employee_search(self, client, auth_headers):
        # API-specific test
        response = client.get(
            "/api/v1/employees/search?query=john",
            headers=auth_headers
        )
        data = self.assert_success_response(response)
        assert isinstance(data["data"], list)
"""