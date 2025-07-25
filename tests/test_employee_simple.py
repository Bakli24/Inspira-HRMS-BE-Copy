"""Simplified employee system tests without complex relationships"""

import pytest
from datetime import date, datetime
from unittest.mock import patch, MagicMock

# Test the core enums and basic functionality
from src.core.enums import (
    EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, MaritalStatusEnum,
    LocationTypeEnum, GradeLevelEnum, ProjectStatusEnum
)


class TestEmployeeEnums:
    """Test employee-related enums"""
    
    def test_employee_status_enum(self):
        """Test employee status enum values"""
        assert EmployeeStatusEnum.ACTIVE == "ACTIVE"
        assert EmployeeStatusEnum.INACTIVE == "INACTIVE"
        assert EmployeeStatusEnum.TERMINATED == "TERMINATED"
        assert EmployeeStatusEnum.ON_LEAVE == "ON_LEAVE"
        assert EmployeeStatusEnum.PROBATION == "PROBATION"
        
        # Test enum count
        assert len(EmployeeStatusEnum) == 5
    
    def test_employment_type_enum(self):
        """Test employment type enum values"""
        assert EmploymentTypeEnum.FULL_TIME == "FULL_TIME"
        assert EmploymentTypeEnum.PART_TIME == "PART_TIME"
        assert EmploymentTypeEnum.CONTRACT == "CONTRACT"
        assert EmploymentTypeEnum.INTERN == "INTERN"
        assert EmploymentTypeEnum.CONSULTANT == "CONSULTANT"
        
        # Test enum count
        assert len(EmploymentTypeEnum) == 5
    
    def test_gender_enum(self):
        """Test gender enum values"""
        assert GenderEnum.MALE == "MALE"
        assert GenderEnum.FEMALE == "FEMALE"
        assert GenderEnum.OTHER == "OTHER"
        assert GenderEnum.PREFER_NOT_TO_SAY == "PREFER_NOT_TO_SAY"
        
        # Test enum count
        assert len(GenderEnum) == 4
    
    def test_marital_status_enum(self):
        """Test marital status enum values"""
        assert MaritalStatusEnum.SINGLE == "SINGLE"
        assert MaritalStatusEnum.MARRIED == "MARRIED"
        assert MaritalStatusEnum.DIVORCED == "DIVORCED"
        assert MaritalStatusEnum.WIDOWED == "WIDOWED"
        assert MaritalStatusEnum.OTHER == "OTHER"
        
        # Test enum count
        assert len(MaritalStatusEnum) == 5
    
    def test_location_type_enum(self):
        """Test location type enum values"""
        assert LocationTypeEnum.HEADQUARTERS == "HEADQUARTERS"
        assert LocationTypeEnum.BRANCH_OFFICE == "BRANCH_OFFICE"
        assert LocationTypeEnum.REMOTE_OFFICE == "REMOTE_OFFICE"
        assert LocationTypeEnum.CLIENT_SITE == "CLIENT_SITE"
        assert LocationTypeEnum.HOME_OFFICE == "HOME_OFFICE"
        
        # Test enum count
        assert len(LocationTypeEnum) == 5
    
    def test_grade_level_enum(self):
        """Test grade level enum values"""
        assert GradeLevelEnum.TRAINEE == "TRAINEE"
        assert GradeLevelEnum.JUNIOR == "JUNIOR"
        assert GradeLevelEnum.SENIOR == "SENIOR"
        assert GradeLevelEnum.LEAD == "LEAD"
        assert GradeLevelEnum.PRINCIPAL == "PRINCIPAL"
        assert GradeLevelEnum.ARCHITECT == "ARCHITECT"
        assert GradeLevelEnum.DIRECTOR == "DIRECTOR"
        assert GradeLevelEnum.VP == "VP"
        
        # Test enum count
        assert len(GradeLevelEnum) == 8
    
    def test_project_status_enum(self):
        """Test project status enum values"""
        assert ProjectStatusEnum.ACTIVE == "ACTIVE"
        assert ProjectStatusEnum.COMPLETED == "COMPLETED"
        assert ProjectStatusEnum.ON_HOLD == "ON_HOLD"
        assert ProjectStatusEnum.CANCELLED == "CANCELLED"
        assert ProjectStatusEnum.PLANNING == "PLANNING"
        
        # Test enum count
        assert len(ProjectStatusEnum) == 5


class TestSuperuserScript:
    """Test superuser creation functionality"""
    
    def test_email_validation(self):
        """Test email validation function"""
        from scripts.create_superuser import validate_email
        
        # Valid emails
        assert validate_email("admin@company.com") is True
        assert validate_email("user.name@domain.co.uk") is True
        assert validate_email("test123@example.org") is True
        
        # Invalid emails
        assert validate_email("invalid-email") is False
        assert validate_email("@domain.com") is False
        assert validate_email("user@") is False
        assert validate_email("user@domain") is False
        assert validate_email("") is False
    
    def test_password_validation(self):
        """Test password strength validation"""
        from scripts.create_superuser import validate_password
        
        # Valid passwords
        is_valid, message = validate_password("StrongPass123")
        assert is_valid is True
        assert message == "Password is valid"
        
        is_valid, message = validate_password("Complex1Password!")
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
        
        # Empty password
        is_valid, message = validate_password("")
        assert is_valid is False
        assert "8 characters" in message
    
    def test_password_hashing(self):
        """Test password hashing function"""
        from scripts.create_superuser import hash_password
        
        password = "TestPassword123"
        hashed = hash_password(password)
        
        # Should be different from original password
        assert hashed != password
        
        # Should be a bcrypt hash (starts with $2b$)
        assert hashed.startswith("$2b$")
        
        # Should have reasonable length
        assert len(hashed) > 50
        
        # Should be consistent (different salt each time)
        hashed2 = hash_password(password)
        assert hashed != hashed2  # Different salt each time


class TestSeederSystem:
    """Test the seeding system"""
    
    def test_countries_data_structure(self):
        """Test that countries data has correct structure"""
        from seeds.data.countries import COUNTRIES_DATA
        
        assert isinstance(COUNTRIES_DATA, list)
        assert len(COUNTRIES_DATA) > 0
        
        # Test first country structure
        first_country = COUNTRIES_DATA[0]
        required_fields = ["name", "iso_code_2", "iso_code_3", "phone_code"]
        for field in required_fields:
            assert field in first_country
            assert first_country[field] is not None
            assert len(str(first_country[field])) > 0
        
        # Test optional fields are present
        optional_fields = ["currency_code", "currency_symbol"]
        for field in optional_fields:
            assert field in first_country
        
        # Test specific countries exist
        country_names = [c["name"] for c in COUNTRIES_DATA]
        assert "United States" in country_names
        assert "India" in country_names
        assert "United Kingdom" in country_names
        assert "Germany" in country_names
    
    def test_countries_data_uniqueness(self):
        """Test that countries data has unique values"""
        from seeds.data.countries import COUNTRIES_DATA
        
        # Test unique ISO codes
        iso2_codes = [c["iso_code_2"] for c in COUNTRIES_DATA]
        iso3_codes = [c["iso_code_3"] for c in COUNTRIES_DATA]
        names = [c["name"] for c in COUNTRIES_DATA]
        
        assert len(iso2_codes) == len(set(iso2_codes)), "ISO 2 codes should be unique"
        assert len(iso3_codes) == len(set(iso3_codes)), "ISO 3 codes should be unique"
        assert len(names) == len(set(names)), "Country names should be unique"
        
        # Test ISO code formats
        for country in COUNTRIES_DATA:
            assert len(country["iso_code_2"]) == 2, f"ISO 2 code should be 2 chars: {country['name']}"
            assert len(country["iso_code_3"]) == 3, f"ISO 3 code should be 3 chars: {country['name']}"
            assert country["iso_code_2"].isupper(), f"ISO 2 should be uppercase: {country['name']}"
            assert country["iso_code_3"].isupper(), f"ISO 3 should be uppercase: {country['name']}"
    
    @patch('seeds.scripts.base_seeder.AsyncSession')
    async def test_base_seeder_functionality(self, mock_async_session):
        """Test base seeder class functionality"""
        from seeds.scripts.base_seeder import BaseSeeder
        from unittest.mock import AsyncMock
        
        # Create a concrete implementation for testing
        class TestSeeder(BaseSeeder):
            @property
            def name(self):
                return "Test"
            
            @property
            def model_class(self):
                return MagicMock()
            
            async def get_seed_data(self):
                return [{"name": "Test Item", "code": "TEST"}]
            
            def get_unique_constraint_fields(self):
                return ["code"]
        
        # Mock session
        mock_session = AsyncMock()
        mock_async_session.return_value.__aenter__.return_value = mock_session
        
        # Mock no existing records
        mock_result = AsyncMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute.return_value = mock_result
        
        # Test seeder
        seeder = TestSeeder()
        result = await seeder.seed(mock_session)
        
        # Verify results
        assert result["total"] == 1
        assert result["created"] == 1
        assert result["skipped"] == 0


class TestDatabaseIntegration:
    """Test database integration without complex models"""
    
    def test_database_url_configuration(self):
        """Test database URL configuration"""
        from src.core.config import get_settings
        
        settings = get_settings()
        assert settings.database_url is not None
        assert "postgresql://" in settings.database_url
        assert "InspiraHRDB" in settings.database_url
    
    def test_async_database_url_conversion(self):
        """Test async database URL conversion"""
        from src.db.database import async_database_url
        
        assert "postgresql+asyncpg://" in async_database_url
        assert "InspiraHRDB" in async_database_url
    
    def test_migration_files_exist(self):
        """Test that migration files exist"""
        import os
        
        migration_dir = "alembic/versions"
        assert os.path.exists(migration_dir), "Migration directory should exist"
        
        migration_files = os.listdir(migration_dir)
        assert len(migration_files) >= 2, "Should have at least 2 migration files"
        
        # Check specific migration files exist
        rbac_exists = any("create_rbac_tables" in f or "001" in f for f in migration_files)
        employee_exists = any("add_employee_models" in f or "002" in f for f in migration_files)
        
        assert rbac_exists, "RBAC migration should exist"
        assert employee_exists, "Employee migration should exist"


class TestAPIEndpoints:
    """Test API endpoint structures"""
    
    @patch('src.api.employees.get_async_session')
    def test_employee_api_imports(self, mock_session):
        """Test that employee API can be imported"""
        try:
            from src.api.employees import router
            assert router is not None
            assert router.prefix == "/employees"
            assert "employees" in router.tags
        except ImportError as e:
            pytest.fail(f"Failed to import employee API: {e}")
    
    def test_api_route_definitions(self):
        """Test API route definitions"""
        from src.api.employees import router
        
        # Get all route paths
        route_paths = [route.path for route in router.routes]
        
        # Check expected routes exist
        expected_routes = [
            "",  # List employees
            "/{employee_id}",  # Get employee by ID
            "/search/{query}",  # Search employees
            "/reference/countries",  # Countries reference
            "/reference/locations",  # Locations reference
            "/reference/grades",  # Grades reference
            "/reference/projects",  # Projects reference
            "/stats/overview"  # Employee stats
        ]
        
        for expected_route in expected_routes:
            full_path = expected_route if expected_route == "" else expected_route
            assert any(full_path in path for path in route_paths), f"Route {expected_route} should exist"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])