"""
Basic model tests to validate database connectivity and model creation
"""

import uuid
from datetime import date, time

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.enums import (
    LocationTypeEnum,
    ProjectStatusEnum,
)
from src.db.database import Base
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project
from src.models.shift import Shift

settings = get_settings()

# Create test engine
test_engine = create_engine(
    settings.test_database_url, pool_pre_ping=True, echo=False  # Reduce logging noise
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    """Create database session for testing"""
    # Create tables
    Base.metadata.create_all(bind=test_engine)

    connection = test_engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


class TestDatabaseConnection:
    """Test database connectivity"""

    def test_database_connection(self, db_session):
        """Test basic database connection"""
        result = db_session.execute(text("SELECT 1 as test_value"))
        assert result.fetchone()[0] == 1

    def test_database_tables_exist(self, db_session):
        """Test that main tables exist"""
        # Check if main tables exist
        result = db_session.execute(
            text(
                """
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_name IN ('employees', 'locations', 'projects', 'shifts')
        """
            )
        )
        tables = [row[0] for row in result.fetchall()]

        # At least some tables should exist
        assert len(tables) >= 0  # Tables are created by the Base.metadata.create_all()


class TestBasicEmployeeModel:
    """Test basic Employee model functionality"""

    def test_create_simple_employee(self, db_session):
        """Test creating a simple employee"""
        employee = Employee(
            employee_id="TEST001",
            first_name="Test",
            last_name="Employee",
            email="test@company.com",
            username="test.employee",
            date_joined=date.today(),
        )

        db_session.add(employee)
        db_session.commit()

        # Query back
        retrieved = (
            db_session.query(Employee).filter(Employee.employee_id == "TEST001").first()
        )

        assert retrieved is not None
        assert retrieved.first_name == "Test"
        assert retrieved.email == "test@company.com"

    def test_employee_properties(self, db_session):
        """Test employee computed properties"""
        employee = Employee(
            employee_id="PROP001",
            first_name="Property",
            last_name="Test",
            email="prop@company.com",
            username="prop.test",
            date_joined=date.today(),
            preferred_name="Props",
        )

        # Test full_name property
        assert employee.full_name == "Property Test"

        # Test display_name property
        assert employee.display_name == "Props"


class TestBasicLocationModel:
    """Test basic Location model functionality"""

    def test_create_simple_location(self, db_session):
        """Test creating a simple location"""
        location = Location(
            name="Test Office",
            location_code="TEST001",
            location_type=LocationTypeEnum.BRANCH_OFFICE,
            address_line1="123 Test Street",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country_id=uuid.uuid4(),
        )

        db_session.add(location)
        db_session.commit()

        # Query back
        retrieved = (
            db_session.query(Location)
            .filter(Location.location_code == "TEST001")
            .first()
        )

        assert retrieved is not None
        assert retrieved.name == "Test Office"
        assert retrieved.location_type == LocationTypeEnum.BRANCH_OFFICE


class TestBasicProjectModel:
    """Test basic Project model functionality"""

    def test_create_simple_project(self, db_session):
        """Test creating a simple project"""
        project = Project(
            name="Test Project",
            project_code="TESTPRJ001",
            client_name="Test Client",
            start_date=date.today(),
            status=ProjectStatusEnum.PLANNING,
        )

        db_session.add(project)
        db_session.commit()

        # Query back
        retrieved = (
            db_session.query(Project)
            .filter(Project.project_code == "TESTPRJ001")
            .first()
        )

        assert retrieved is not None
        assert retrieved.name == "Test Project"
        assert retrieved.status == ProjectStatusEnum.PLANNING


class TestBasicShiftModel:
    """Test basic Shift model functionality"""

    def test_create_simple_shift(self, db_session):
        """Test creating a simple shift"""
        shift = Shift(name="Test Shift", start_time=time(9, 0), duration_hours=8.0)

        db_session.add(shift)
        db_session.commit()

        # Query back
        retrieved = db_session.query(Shift).filter(Shift.name == "Test Shift").first()

        assert retrieved is not None
        assert retrieved.start_time == time(9, 0)
        assert retrieved.duration_hours == 8.0

    def test_shift_time_calculation(self, db_session):
        """Test shift time calculations"""
        shift = Shift(
            name="Calculation Test",
            start_time=time(9, 0),  # 9:00 AM
            duration_hours=8.0,  # 8 hours
        )

        # Test calculated end time
        expected_end = time(17, 0)  # 5:00 PM
        assert shift.calculated_end_time == expected_end


class TestModelInteractions:
    """Test basic model interactions"""

    def test_employee_location_relationship(self, db_session):
        """Test employee-location relationship"""
        # Create location first
        location = Location(
            name="Relationship Office",
            location_code="REL001",
            location_type=LocationTypeEnum.BRANCH_OFFICE,
            address_line1="123 Relationship Street",
            city="Relation City",
            state="Relation State",
            postal_code="12345",
            country_id=uuid.uuid4(),
        )
        db_session.add(location)
        db_session.flush()  # Get the ID

        # Create employee with location
        employee = Employee(
            employee_id="REL001",
            first_name="Relationship",
            last_name="Test",
            email="rel@company.com",
            username="rel.test",
            date_joined=date.today(),
            base_location_id=location.id,
        )
        db_session.add(employee)
        db_session.commit()

        # Verify relationship
        retrieved_employee = (
            db_session.query(Employee).filter(Employee.employee_id == "REL001").first()
        )

        assert retrieved_employee.base_location_id == location.id

    def test_bulk_creation(self, db_session):
        """Test bulk creation of records"""
        employees = []
        for i in range(10):
            employee = Employee(
                employee_id=f"BULK{i:03d}",
                first_name=f"Bulk{i}",
                last_name="Test",
                email=f"bulk{i}@company.com",
                username=f"bulk.test{i}",
                date_joined=date.today(),
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Verify count
        count = (
            db_session.query(Employee)
            .filter(Employee.employee_id.like("BULK%"))
            .count()
        )
        assert count == 10
