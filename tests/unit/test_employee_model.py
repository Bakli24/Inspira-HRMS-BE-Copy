"""
Comprehensive test cases for Employee model.
Tests all fields, validations, relationships, and edge cases for production readiness.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.enums import (
    EmployeeStatusEnum,
    EmploymentTypeEnum,
    GenderEnum,
    LocationTypeEnum,
    MaritalStatusEnum,
    ProjectStatusEnum,
)
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project


class TestEmployeeModel:
    """Test Employee model creation, validation, and constraints"""

    def test_create_minimal_employee(self, db_session: Session):
        """Test creating employee with minimal required fields"""
        employee = Employee(
            employee_id="EMP001",
            first_name="John",
            last_name="Doe",
            email="john.doe@company.com",
            username="john.doe",
            date_joined=date.today(),
        )

        db_session.add(employee)
        db_session.commit()

        assert employee.id is not None
        assert employee.employee_id == "EMP001"
        assert employee.full_name == "John Doe"
        assert employee.is_active is True
        assert employee.status == EmployeeStatusEnum.ACTIVE
        assert employee.employment_type == EmploymentTypeEnum.FULL_TIME

    def test_create_complete_employee(self, db_session: Session):
        """Test creating employee with all fields populated"""
        join_date = date(2024, 1, 15)
        birth_date = date(1990, 5, 20)

        employee = Employee(
            employee_id="EMP002",
            employee_number="HR2024001",
            title="Mr.",
            first_name="Michael",
            middle_name="James",
            last_name="Smith",
            suffix="Jr.",
            preferred_name="Mike",
            email="michael.smith@company.com",
            personal_email="mike.smith@gmail.com",
            phone="+1234567890",
            mobile="+1987654321",
            emergency_contact_name="Jane Smith",
            emergency_contact_phone="+1122334455",
            emergency_contact_relation="Spouse",
            username="michael.smith",
            password_hash="hashed_password_123",
            is_password_set=True,
            date_of_birth=birth_date,
            gender=GenderEnum.MALE,
            marital_status=MaritalStatusEnum.MARRIED,
            nationality="American",
            date_joined=join_date,
            date_of_confirmation=join_date + timedelta(days=90),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE,
            notice_period_days=30,
            job_title="Senior Software Engineer",
            job_description="Full-stack development and team leadership",
            skills="Python, React, PostgreSQL, Docker",
            certifications="AWS Certified Solutions Architect",
            is_remote_eligible=True,
            work_from_home_days=3,
            is_manager=True,
            bio="Experienced software engineer with 8 years in web development",
            profile_picture_url="https://example.com/profiles/michael.jpg",
            linkedin_url="https://linkedin.com/in/michael-smith",
        )

        db_session.add(employee)
        db_session.commit()
        db_session.refresh(employee)

        # Verify all fields are set correctly
        assert employee.employee_id == "EMP002"
        assert employee.employee_number == "HR2024001"
        assert employee.full_name == "Michael James Smith Jr."
        assert employee.display_name == "Mike"  # Uses preferred name
        assert employee.date_of_birth == birth_date
        assert employee.age >= 33  # Age calculation
        assert employee.gender == GenderEnum.MALE
        assert employee.marital_status == MaritalStatusEnum.MARRIED
        assert employee.is_manager is True
        assert employee.work_from_home_days == 3

    def test_employee_unique_constraints(self, db_session: Session):
        """Test unique constraints on employee_id, email, username"""
        # Create first employee
        employee1 = Employee(
            employee_id="EMP003",
            first_name="Alice",
            last_name="Johnson",
            email="alice@company.com",
            username="alice.johnson",
            date_joined=date.today(),
        )
        db_session.add(employee1)
        db_session.commit()

        # Try to create employee with duplicate employee_id
        with pytest.raises(IntegrityError):
            employee2 = Employee(
                employee_id="EMP003",  # Duplicate
                first_name="Bob",
                last_name="Wilson",
                email="bob@company.com",
                username="bob.wilson",
                date_joined=date.today(),
            )
            db_session.add(employee2)
            db_session.commit()

        db_session.rollback()

        # Try to create employee with duplicate email
        with pytest.raises(IntegrityError):
            employee3 = Employee(
                employee_id="EMP004",
                first_name="Charlie",
                last_name="Brown",
                email="alice@company.com",  # Duplicate
                username="charlie.brown",
                date_joined=date.today(),
            )
            db_session.add(employee3)
            db_session.commit()

        db_session.rollback()

        # Try to create employee with duplicate username
        with pytest.raises(IntegrityError):
            employee4 = Employee(
                employee_id="EMP005",
                first_name="David",
                last_name="Davis",
                email="david@company.com",
                username="alice.johnson",  # Duplicate
                date_joined=date.today(),
            )
            db_session.add(employee4)
            db_session.commit()

    def test_employee_relationships(self, db_session: Session):
        """Test employee relationships with location, project, and manager"""
        # Create location
        location = Location(
            name="Main Office",
            location_code="NYC001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Main St",
            city="New York",
            state="NY",
            postal_code="10001",
            country_id=uuid.uuid4(),
        )
        db_session.add(location)
        db_session.flush()

        # Create project
        project = Project(
            name="Project Alpha",
            project_code="PRJ001",
            client_name="Client A",
            start_date=date.today(),
            status=ProjectStatusEnum.ACTIVE,
        )
        db_session.add(project)
        db_session.flush()

        # Create manager
        manager = Employee(
            employee_id="MGR001",
            first_name="Manager",
            last_name="Boss",
            email="manager@company.com",
            username="manager.boss",
            date_joined=date.today(),
            is_manager=True,
        )
        db_session.add(manager)
        db_session.flush()

        # Create employee with relationships
        employee = Employee(
            employee_id="EMP006",
            first_name="Team",
            last_name="Member",
            email="team.member@company.com",
            username="team.member",
            date_joined=date.today(),
            base_location_id=location.id,
            current_project_id=project.id,
            manager_l1_id=manager.id,
        )
        db_session.add(employee)
        db_session.commit()
        db_session.refresh(employee)

        # Verify relationships
        assert employee.base_location.name == "Main Office"
        assert employee.project.name == "Project Alpha"
        assert employee.manager_l1.first_name == "Manager"

    def test_employee_status_transitions(self, db_session: Session):
        """Test employee status transitions and termination"""
        employee = Employee(
            employee_id="EMP007",
            first_name="Status",
            last_name="Test",
            email="status.test@company.com",
            username="status.test",
            date_joined=date.today(),
            status=EmployeeStatusEnum.ACTIVE,
        )
        db_session.add(employee)
        db_session.commit()

        # Test status change to inactive
        employee.status = EmployeeStatusEnum.INACTIVE
        employee.termination_date = date.today()
        employee.termination_reason = "Resignation"
        db_session.commit()

        assert employee.status == EmployeeStatusEnum.INACTIVE
        assert employee.termination_date == date.today()
        assert employee.is_terminated is True

    def test_employee_authentication_fields(self, db_session: Session):
        """Test authentication-related fields and methods"""
        employee = Employee(
            employee_id="EMP008",
            first_name="Auth",
            last_name="User",
            email="auth.user@company.com",
            username="auth.user",
            date_joined=date.today(),
        )
        db_session.add(employee)
        db_session.commit()

        # Test password management
        assert employee.is_password_set is False
        employee.password_hash = "hashed_password"
        employee.is_password_set = True

        # Test login attempts and locking
        employee.login_attempts = 3
        employee.is_locked = True

        db_session.commit()

        assert employee.is_password_set is True
        assert employee.login_attempts == 3
        assert employee.is_locked is True

    def test_employee_permission_flags(self, db_session: Session):
        """Test RBAC permission flags"""
        employee = Employee(
            employee_id="EMP009",
            first_name="Permission",
            last_name="Test",
            email="permission.test@company.com",
            username="permission.test",
            date_joined=date.today(),
            is_admin=True,
            is_hr=True,
            is_manager=True,
            is_finance=False,
        )
        db_session.add(employee)
        db_session.commit()

        assert employee.is_admin is True
        assert employee.is_hr is True
        assert employee.is_manager is True
        assert employee.is_finance is False
        assert employee.is_system_user is True  # Default

    def test_employee_work_arrangements(self, db_session: Session):
        """Test work arrangement fields"""
        employee = Employee(
            employee_id="EMP010",
            first_name="Remote",
            last_name="Worker",
            email="remote.worker@company.com",
            username="remote.worker",
            date_joined=date.today(),
            is_remote_eligible=True,
            work_from_home_days=4,
            employment_type=EmploymentTypeEnum.CONTRACT,
        )
        db_session.add(employee)
        db_session.commit()

        assert employee.is_remote_eligible is True
        assert employee.work_from_home_days == 4
        assert employee.employment_type == EmploymentTypeEnum.CONTRACT

    def test_employee_validation_edge_cases(self, db_session: Session):
        """Test edge cases and validation scenarios"""

        # Test employee with future join date
        future_date = date.today() + timedelta(days=30)
        employee = Employee(
            employee_id="EMP011",
            first_name="Future",
            last_name="Employee",
            email="future@company.com",
            username="future.employee",
            date_joined=future_date,
        )
        db_session.add(employee)
        db_session.commit()

        assert employee.date_joined == future_date

        # Test employee with very old birth date
        old_birth_date = date(1950, 1, 1)
        employee.date_of_birth = old_birth_date
        db_session.commit()

        assert employee.age >= 70

        # Test maximum field lengths
        long_employee = Employee(
            employee_id="E" * 50,  # Max length test
            first_name="F" * 100,  # Max length test
            last_name="L" * 100,  # Max length test
            email="test@" + "domain" * 40 + ".com",  # Long email
            username="user" * 25,  # Long username
            date_joined=date.today(),
        )
        db_session.add(long_employee)
        db_session.commit()

        assert len(long_employee.employee_id) == 50
        assert len(long_employee.first_name) == 100

    def test_employee_computed_properties(self, db_session: Session):
        """Test computed properties and methods"""
        birth_date = date(1990, 6, 15)
        employee = Employee(
            employee_id="EMP012",
            first_name="Computed",
            last_name="Properties",
            email="computed@company.com",
            username="computed.properties",
            date_joined=date.today(),
            date_of_birth=birth_date,
            preferred_name="Comp",
        )
        db_session.add(employee)
        db_session.commit()

        # Test full_name property
        assert employee.full_name == "Computed Properties"

        # Test display_name property (should use preferred_name)
        assert employee.display_name == "Comp"

        # Test age calculation
        today = date.today()
        expected_age = today.year - birth_date.year
        if today.month < birth_date.month or (
            today.month == birth_date.month and today.day < birth_date.day
        ):
            expected_age -= 1
        assert employee.age == expected_age

        # Test is_terminated property
        assert employee.is_terminated is False

        employee.termination_date = date.today()
        assert employee.is_terminated is True

    def test_employee_audit_fields(self, db_session: Session):
        """Test audit trail fields and timestamps"""
        before_create = datetime.now(UTC)

        employee = Employee(
            employee_id="EMP013",
            first_name="Audit",
            last_name="Test",
            email="audit@company.com",
            username="audit.test",
            date_joined=date.today(),
        )
        db_session.add(employee)
        db_session.commit()

        after_create = datetime.now(UTC)

        # Verify creation timestamps
        assert before_create <= employee.created_at <= after_create
        assert before_create <= employee.updated_at <= after_create

        # Test update timestamp
        original_updated_at = employee.updated_at
        employee.first_name = "Updated"
        db_session.commit()

        assert employee.updated_at > original_updated_at

    def test_employee_hierarchical_relationships(self, db_session: Session):
        """Test manager-subordinate relationships"""
        # Create CEO
        ceo = Employee(
            employee_id="CEO001",
            first_name="Chief",
            last_name="Executive",
            email="ceo@company.com",
            username="ceo",
            date_joined=date.today(),
            is_admin=True,
        )
        db_session.add(ceo)
        db_session.flush()

        # Create VP reporting to CEO
        vp = Employee(
            employee_id="VP001",
            first_name="Vice",
            last_name="President",
            email="vp@company.com",
            username="vp",
            date_joined=date.today(),
            manager_l1_id=ceo.id,
            is_manager=True,
        )
        db_session.add(vp)
        db_session.flush()

        # Create Manager reporting to VP
        manager = Employee(
            employee_id="MGR002",
            first_name="Department",
            last_name="Manager",
            email="dept.manager@company.com",
            username="dept.manager",
            date_joined=date.today(),
            manager_l1_id=vp.id,
            manager_l2_id=ceo.id,
            is_manager=True,
        )
        db_session.add(manager)
        db_session.flush()

        # Create Employee reporting to Manager
        employee = Employee(
            employee_id="EMP014",
            first_name="Team",
            last_name="Player",
            email="team.player@company.com",
            username="team.player",
            date_joined=date.today(),
            manager_l1_id=manager.id,
            manager_l2_id=vp.id,
        )
        db_session.add(employee)
        db_session.commit()

        # Verify hierarchical relationships
        assert employee.manager_l1.employee_id == "MGR002"
        assert employee.manager_l2.employee_id == "VP001"
        assert manager.manager_l1.employee_id == "VP001"
        assert manager.manager_l2.employee_id == "CEO001"
        assert vp.manager_l1.employee_id == "CEO001"
        assert ceo.manager_l1 is None  # CEO has no manager

    def test_employee_bulk_operations(self, db_session: Session):
        """Test bulk creation and operations for performance"""
        employees = []
        for i in range(100):
            employee = Employee(
                employee_id=f"BULK{i:03d}",
                first_name=f"Employee{i}",
                last_name="BulkTest",
                email=f"bulk{i}@company.com",
                username=f"bulk.employee{i}",
                date_joined=date.today(),
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Verify all employees were created
        count = (
            db_session.query(Employee)
            .filter(Employee.employee_id.like("BULK%"))
            .count()
        )
        assert count == 100

        # Test bulk update
        db_session.query(Employee).filter(Employee.employee_id.like("BULK%")).update(
            {Employee.is_remote_eligible: True}
        )
        db_session.commit()

        # Verify bulk update
        remote_count = (
            db_session.query(Employee)
            .filter(
                Employee.employee_id.like("BULK%"), Employee.is_remote_eligible == True
            )
            .count()
        )
        assert remote_count == 100
