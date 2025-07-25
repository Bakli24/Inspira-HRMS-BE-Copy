"""Test cases for the employee system"""

import pytest
from datetime import date, datetime
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import AsyncMock, patch

from src.main import app
from src.models.employee import Employee
from src.models.country import Country
from src.models.location import Location
from src.models.grade import Grade
from src.models.project import Project
from src.db.database import get_async_session
from src.core.enums import (
    EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, 
    LocationTypeEnum, GradeLevelEnum, ProjectStatusEnum
)


client = TestClient(app)


class TestEmployeeModel:
    """Test Employee model functionality"""
    
    def test_employee_full_name_property(self):
        """Test full name property construction"""
        employee = Employee(
            employee_id="EMP001",
            title="Mr.",
            first_name="John",
            middle_name="William",
            last_name="Doe",
            suffix="Jr.",
            email="john.doe@company.com",
            username="johndoe",
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE
        )
        
        assert employee.full_name == "Mr. John William Doe Jr."
    
    def test_employee_display_name_property(self):
        """Test display name property with preferred name"""
        employee = Employee(
            employee_id="EMP002",
            first_name="Robert",
            last_name="Smith",
            preferred_name="Bob",
            email="robert.smith@company.com",
            username="rsmith",
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE
        )
        
        assert employee.display_name == "Bob"
        
        # Test without preferred name
        employee.preferred_name = None
        assert employee.display_name == "Robert Smith"
    
    def test_years_of_service_calculation(self):
        """Test years of service calculation"""
        from datetime import timedelta
        
        # Employee joined 2 years ago
        join_date = date.today() - timedelta(days=730)  # Approximately 2 years
        
        employee = Employee(
            employee_id="EMP003",
            first_name="Jane",
            last_name="Doe",
            email="jane.doe@company.com",
            username="janedoe",
            date_joined=join_date,
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE
        )
        
        # Should be approximately 2 years
        assert 1.9 <= employee.years_of_service <= 2.1
    
    def test_is_new_hire_property(self):
        """Test new hire identification"""
        from datetime import timedelta
        
        # New hire (30 days ago)
        new_employee = Employee(
            employee_id="EMP004",
            first_name="New",
            last_name="Hire",
            email="new.hire@company.com",
            username="newhire",
            date_joined=date.today() - timedelta(days=30),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.PROBATION
        )
        
        assert new_employee.is_new_hire is True
        
        # Confirmed employee
        confirmed_employee = Employee(
            employee_id="EMP005",
            first_name="Confirmed",
            last_name="Employee",
            email="confirmed@company.com",
            username="confirmed",
            date_joined=date.today() - timedelta(days=30),
            date_of_confirmation=date.today() - timedelta(days=1),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE
        )
        
        assert confirmed_employee.is_new_hire is False
    
    def test_needs_password_setup_property(self):
        """Test password setup requirement"""
        # Employee without password
        employee = Employee(
            employee_id="EMP006",
            first_name="Password",
            last_name="Needed",
            email="password.needed@company.com",
            username="passwordneeded",
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE,
            is_password_set=False,
            password_hash=None
        )
        
        assert employee.needs_password_setup is True
        
        # Employee with password
        employee.is_password_set = True
        employee.password_hash = "hashed_password"
        assert employee.needs_password_setup is False


class TestEmployeeAPI:
    """Test Employee API endpoints"""
    
    @pytest.mark.asyncio
    async def test_list_employees_endpoint(self):
        """Test the list employees endpoint"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        
        # Override the dependency
        async def mock_get_session():
            return mock_db
        
        app.dependency_overrides[get_async_session] = mock_get_session
        
        # Mock employee data
        mock_employee = Employee(
            id="123e4567-e89b-12d3-a456-426614174000",
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
            email="john.doe@company.com",
            username="johndoe",
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE,
            job_title="Software Engineer",
            is_active=True
        )
        
        # Mock the database query result
        mock_result = AsyncMock()
        mock_scalars = AsyncMock()
        mock_scalars.all.return_value = [mock_employee]
        mock_result.scalars.return_value = mock_scalars
        mock_db.execute.return_value = mock_result
        
        # Make request
        response = client.get("/api/v1/employees")
        
        try:
            # Verify response
            assert response.status_code == 200
            data = response.json()
            assert len(data) == 1
            assert data[0]["employee_id"] == "EMP001"
            assert data[0]["full_name"] == "John Doe"
            assert data[0]["email"] == "john.doe@company.com"
        finally:
            # Clean up dependency override
            app.dependency_overrides.clear()
    
    @pytest.mark.asyncio
    @patch('src.api.employees.get_async_session')
    async def test_get_employee_by_id_endpoint(self, mock_session):
        """Test get employee by ID endpoint"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session.return_value = mock_db
        
        # Mock employee data
        mock_employee = Employee(
            id="123e4567-e89b-12d3-a456-426614174000",
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
            email="john.doe@company.com",
            username="johndoe",
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE,
            job_title="Software Engineer",
            is_active=True
        )
        
        # Mock the database query result
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = mock_employee
        mock_db.execute.return_value = mock_result
        
        # Make request
        response = client.get("/api/v1/employees/EMP001")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["employee_id"] == "EMP001"
        assert data["first_name"] == "John"
        assert data["last_name"] == "Doe"
        assert data["email"] == "john.doe@company.com"
    
    @pytest.mark.asyncio
    @patch('src.api.employees.get_async_session')
    async def test_get_employee_not_found(self, mock_session):
        """Test get employee endpoint when employee not found"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session.return_value = mock_db
        
        # Mock empty result
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result
        
        # Make request
        response = client.get("/api/v1/employees/NONEXISTENT")
        
        # Verify 404 response
        assert response.status_code == 404
        assert response.json()["detail"] == "Employee not found"
    
    @pytest.mark.asyncio
    @patch('src.api.employees.get_async_session')
    async def test_search_employees_endpoint(self, mock_session):
        """Test employee search endpoint"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session.return_value = mock_db
        
        # Mock search results
        mock_employee = Employee(
            id="123e4567-e89b-12d3-a456-426614174000",
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
            email="john.doe@company.com",
            username="johndoe",
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE,
            job_title="Software Engineer",
            is_active=True
        )
        
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = [mock_employee]
        mock_db.execute.return_value = mock_result
        
        # Make search request
        response = client.get("/api/v1/employees/search/john")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["employee_id"] == "EMP001"
        assert data[0]["full_name"] == "John Doe"
    
    @pytest.mark.asyncio
    @patch('src.api.employees.get_async_session')
    async def test_employee_stats_endpoint(self, mock_session):
        """Test employee statistics endpoint"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session.return_value = mock_db
        
        # Mock employee data for stats
        mock_employees = [
            Employee(employee_id="EMP001", status=EmployeeStatusEnum.ACTIVE, date_joined=date.today()),
            Employee(employee_id="EMP002", status=EmployeeStatusEnum.ACTIVE, date_joined=date.today()),
            Employee(employee_id="EMP003", status=EmployeeStatusEnum.ON_LEAVE, date_joined=date.today()),
        ]
        
        # Mock query results
        mock_result_total = AsyncMock()
        mock_result_total.scalars.return_value.all.return_value = mock_employees
        
        mock_result_status = AsyncMock()
        mock_result_status.all.return_value = [
            (EmployeeStatusEnum.ACTIVE, "dummy"),
            (EmployeeStatusEnum.ACTIVE, "dummy"),
            (EmployeeStatusEnum.ON_LEAVE, "dummy"),
        ]
        
        mock_result_new_hires = AsyncMock()
        mock_result_new_hires.scalars.return_value.all.return_value = mock_employees  # All are new hires
        
        mock_db.execute.side_effect = [mock_result_total, mock_result_status, mock_result_new_hires]
        
        # Make request
        response = client.get("/api/v1/employees/stats/overview")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["total_employees"] == 3
        assert data["active_count"] == 2
        assert data["on_leave_count"] == 1
        assert data["new_hires_last_90_days"] == 3


class TestReferenceDataAPI:
    """Test reference data endpoints"""
    
    @pytest.mark.asyncio
    @patch('src.api.employees.get_async_session')
    async def test_list_countries_endpoint(self, mock_session):
        """Test countries reference data endpoint"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session.return_value = mock_db
        
        # Mock country data
        mock_country = Country(
            id="123e4567-e89b-12d3-a456-426614174000",
            name="United States",
            iso_code_2="US",
            iso_code_3="USA",
            phone_code="+1",
            currency_code="USD",
            currency_symbol="$",
            is_active=True
        )
        
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = [mock_country]
        mock_db.execute.return_value = mock_result
        
        # Make request
        response = client.get("/api/v1/employees/reference/countries")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "United States"
        assert data[0]["iso_code_2"] == "US"
        assert data[0]["currency_code"] == "USD"
    
    @pytest.mark.asyncio
    @patch('src.api.employees.get_async_session')
    async def test_list_locations_endpoint(self, mock_session):
        """Test locations reference data endpoint"""
        # Mock database session
        mock_db = AsyncMock(spec=AsyncSession)
        mock_session.return_value = mock_db
        
        # Mock location data
        mock_location = Location(
            id="123e4567-e89b-12d3-a456-426614174000",
            name="New York Office",
            location_code="NYC",
            location_type=LocationTypeEnum.HEADQUARTERS,
            address_line1="123 Main St",
            city="New York",
            state="NY",
            country_id="country-uuid",
            timezone="America/New_York",
            is_active=True
        )
        
        mock_result = AsyncMock()
        mock_result.scalars.return_value.all.return_value = [mock_location]
        mock_db.execute.return_value = mock_result
        
        # Make request
        response = client.get("/api/v1/employees/reference/locations")
        
        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["name"] == "New York Office"
        assert data[0]["location_code"] == "NYC"
        assert data[0]["location_type"] == LocationTypeEnum.HEADQUARTERS


class TestSuperuserScript:
    """Test superuser creation functionality"""
    
    def test_email_validation(self):
        """Test email validation function"""
        from scripts.create_superuser import validate_email
        
        # Valid emails
        assert validate_email("admin@company.com") is True
        assert validate_email("user.name@domain.co.uk") is True
        
        # Invalid emails
        assert validate_email("invalid-email") is False
        assert validate_email("@domain.com") is False
        assert validate_email("user@") is False
    
    def test_password_validation(self):
        """Test password strength validation"""
        from scripts.create_superuser import validate_password
        
        # Valid password
        is_valid, message = validate_password("StrongPass123")
        assert is_valid is True
        assert message == "Password is valid"
        
        # Too short
        is_valid, message = validate_password("Short1")
        assert is_valid is False
        assert "8 characters" in message
        
        # No uppercase
        is_valid, message = validate_password("lowercase123")
        assert is_valid is False
        assert "uppercase" in message
        
        # No lowercase
        is_valid, message = validate_password("UPPERCASE123")
        assert is_valid is False
        assert "lowercase" in message
        
        # No digit
        is_valid, message = validate_password("NoDigitPassword")
        assert is_valid is False
        assert "digit" in message
    
    def test_password_hashing(self):
        """Test password hashing function"""
        from scripts.create_superuser import hash_password
        
        password = "TestPassword123"
        hashed = hash_password(password)
        
        # Should be different from original password
        assert hashed != password
        
        # Should be a bcrypt hash (starts with $2b$)
        assert hashed.startswith("$2b$")
        
        # Should be consistent
        hashed2 = hash_password(password)
        assert hashed != hashed2  # Different salt each time


class TestIntegration:
    """Integration tests for the employee system"""
    
    def test_database_migration_success(self):
        """Verify that database migrations ran successfully"""
        # This would typically check that tables exist and have correct structure
        # For now, we'll check that the migration files exist
        import os
        
        migration_dir = "alembic/versions"
        assert os.path.exists(migration_dir)
        
        # Check that both migration files exist
        migration_files = os.listdir(migration_dir)
        rbac_migration = any("create_rbac_tables" in f for f in migration_files)
        employee_migration = any("add_employee_models" in f for f in migration_files)
        
        assert rbac_migration, "RBAC migration file not found"
        assert employee_migration, "Employee migration file not found"
    
    def test_model_imports(self):
        """Test that all models can be imported successfully"""
        try:
            from src.models import (
                Employee, Country, Location, Grade, Project,
                User, Role, Permission, UserRole, Department
            )
            
            # Basic instantiation test
            employee = Employee(
                employee_id="TEST001",
                first_name="Test",
                last_name="User",
                email="test@company.com",
                username="testuser",
                date_joined=date.today(),
                employment_type=EmploymentTypeEnum.FULL_TIME,
                status=EmployeeStatusEnum.ACTIVE
            )
            
            assert employee.employee_id == "TEST001"
            assert employee.full_name == "Test User"
            
        except ImportError as e:
            pytest.fail(f"Failed to import models: {e}")
    
    def test_enum_definitions(self):
        """Test that all enums are properly defined"""
        # Test employee enums
        assert EmployeeStatusEnum.ACTIVE == "ACTIVE"
        assert EmploymentTypeEnum.FULL_TIME == "FULL_TIME"
        assert GenderEnum.MALE == "MALE"
        
        # Test location/project enums
        assert LocationTypeEnum.HEADQUARTERS == "HEADQUARTERS"
        assert GradeLevelEnum.SENIOR == "SENIOR"
        assert ProjectStatusEnum.ACTIVE == "ACTIVE"
        
        # Verify enum completeness
        assert len(EmployeeStatusEnum) == 5  # ACTIVE, INACTIVE, TERMINATED, ON_LEAVE, PROBATION
        assert len(EmploymentTypeEnum) == 5  # FULL_TIME, PART_TIME, CONTRACT, INTERN, CONSULTANT
        assert len(GenderEnum) == 4  # MALE, FEMALE, OTHER, PREFER_NOT_TO_SAY


# Fixtures for test setup
@pytest.fixture
def sample_employee_data():
    """Sample employee data for testing"""
    return {
        "employee_id": "EMP001",
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@company.com",
        "username": "johndoe",
        "date_joined": date.today(),
        "employment_type": EmploymentTypeEnum.FULL_TIME,
        "status": EmployeeStatusEnum.ACTIVE,
        "job_title": "Software Engineer"
    }


@pytest.fixture
def sample_reference_data():
    """Sample reference data for testing"""
    return {
        "country": {
            "name": "United States",
            "iso_code_2": "US",
            "iso_code_3": "USA",
            "phone_code": "+1",
            "currency_code": "USD",
            "currency_symbol": "$"
        },
        "location": {
            "name": "Headquarters",
            "location_code": "HQ",
            "location_type": LocationTypeEnum.HEADQUARTERS,
            "address_line1": "123 Business Ave",
            "city": "New York",
            "state": "NY",
            "postal_code": "10001"
        },
        "grade": {
            "name": "Senior Software Engineer",
            "code": "SSE",
            "level": GradeLevelEnum.SENIOR,
            "min_salary": 80000.00,
            "max_salary": 120000.00
        }
    }


if __name__ == "__main__":
    pytest.main([__file__, "-v"])