"""
Comprehensive API integration tests for Employee endpoints.
Tests CRUD operations, authentication, authorization, and edge cases.
"""

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from src.core.enums import (
    EmployeeStatusEnum,
    EmploymentTypeEnum,
    LocationTypeEnum,
    ProjectStatusEnum,
)
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project


class TestEmployeeAPI:
    """Test Employee API endpoints"""

    @pytest.fixture
    def sample_employee_data(self):
        """Sample employee data for testing"""
        return {
            "employee_id": "API001",
            "first_name": "API",
            "last_name": "Test",
            "email": "api.test@company.com",
            "username": "api.test",
            "date_joined": date.today().isoformat(),
            "phone": "+1-555-123-4567",
            "job_title": "Software Engineer",
            "employment_type": EmploymentTypeEnum.FULL_TIME.value,
            "status": EmployeeStatusEnum.ACTIVE.value,
        }

    @pytest.fixture
    def test_location(self, db_session):
        """Create test location"""
        location = Location(
            name="API Test Office",
            location_code="API001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 API Street",
            city="API City",
            state="API State",
            postal_code="12345",
            country_id=uuid.uuid4(),
        )
        db_session.add(location)
        db_session.flush()
        return location

    @pytest.fixture
    def test_project(self, db_session):
        """Create test project"""
        project = Project(
            name="API Test Project",
            project_code="APIPRJ001",
            client_name="API Test Client",
            start_date=date.today(),
            status=ProjectStatusEnum.ACTIVE,
        )
        db_session.add(project)
        db_session.flush()
        return project

    def test_create_employee_success(self, client: TestClient, sample_employee_data):
        """Test successful employee creation"""
        response = client.post("/api/v1/employees/", json=sample_employee_data)

        assert response.status_code == 201
        data = response.json()
        assert data["employee_id"] == sample_employee_data["employee_id"]
        assert data["email"] == sample_employee_data["email"]
        assert data["status"] == EmployeeStatusEnum.ACTIVE.value
        assert "id" in data

    def test_create_employee_duplicate_employee_id(
        self, client: TestClient, sample_employee_data, db_session
    ):
        """Test creating employee with duplicate employee_id"""
        # Create first employee
        employee = Employee(**sample_employee_data, date_joined=date.today())
        db_session.add(employee)
        db_session.commit()

        # Try to create duplicate
        response = client.post("/api/v1/employees/", json=sample_employee_data)

        assert response.status_code == 400
        assert "employee_id" in response.json()["detail"].lower()

    def test_create_employee_invalid_email(
        self, client: TestClient, sample_employee_data
    ):
        """Test creating employee with invalid email"""
        sample_employee_data["email"] = "invalid-email"

        response = client.post("/api/v1/employees/", json=sample_employee_data)

        assert response.status_code == 422
        error_detail = response.json()["detail"]
        assert any("email" in str(error).lower() for error in error_detail)

    def test_create_employee_missing_required_fields(self, client: TestClient):
        """Test creating employee with missing required fields"""
        incomplete_data = {
            "first_name": "Incomplete",
            "last_name": "Employee",
            # Missing employee_id, email, username, date_joined
        }

        response = client.post("/api/v1/employees/", json=incomplete_data)

        assert response.status_code == 422
        error_detail = response.json()["detail"]
        required_fields = ["employee_id", "email", "username", "date_joined"]

        for field in required_fields:
            assert any(field in str(error).lower() for error in error_detail)

    def test_get_employee_by_id(
        self, client: TestClient, db_session, sample_employee_data
    ):
        """Test retrieving employee by ID"""
        # Create employee
        employee = Employee(**sample_employee_data, date_joined=date.today())
        db_session.add(employee)
        db_session.commit()
        db_session.refresh(employee)

        response = client.get(f"/api/v1/employees/{employee.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(employee.id)
        assert data["employee_id"] == sample_employee_data["employee_id"]

    def test_get_employee_not_found(self, client: TestClient):
        """Test retrieving non-existent employee"""
        fake_id = uuid.uuid4()
        response = client.get(f"/api/v1/employees/{fake_id}")

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_get_employees_list(self, client: TestClient, db_session):
        """Test retrieving employees list with pagination"""
        # Create multiple employees
        employees = []
        for i in range(15):
            employee = Employee(
                employee_id=f"LIST{i:03d}",
                first_name=f"Employee{i}",
                last_name="ListTest",
                email=f"list{i}@company.com",
                username=f"list.employee{i}",
                date_joined=date.today(),
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Test default pagination
        response = client.get("/api/v1/employees/")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert "size" in data
        assert len(data["items"]) <= 50  # Default page size

        # Test custom pagination
        response = client.get("/api/v1/employees/?page=1&size=5")

        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) <= 5
        assert data["page"] == 1
        assert data["size"] == 5

    def test_update_employee(
        self, client: TestClient, db_session, sample_employee_data
    ):
        """Test updating employee information"""
        # Create employee
        employee = Employee(**sample_employee_data, date_joined=date.today())
        db_session.add(employee)
        db_session.commit()
        db_session.refresh(employee)

        # Update data
        update_data = {
            "first_name": "Updated",
            "job_title": "Senior Software Engineer",
            "phone": "+1-555-999-8888",
        }

        response = client.put(f"/api/v1/employees/{employee.id}", json=update_data)

        assert response.status_code == 200
        data = response.json()
        assert data["first_name"] == "Updated"
        assert data["job_title"] == "Senior Software Engineer"
        assert data["phone"] == "+1-555-999-8888"

    def test_update_employee_not_found(self, client: TestClient):
        """Test updating non-existent employee"""
        fake_id = uuid.uuid4()
        update_data = {"first_name": "Updated"}

        response = client.put(f"/api/v1/employees/{fake_id}", json=update_data)

        assert response.status_code == 404

    def test_employee_search(self, client: TestClient, db_session):
        """Test employee search functionality"""
        # Create searchable employees
        search_employees = [
            Employee(
                employee_id="SEARCH001",
                first_name="John",
                last_name="Smith",
                email="john.smith@company.com",
                username="john.smith",
                date_joined=date.today(),
                job_title="Software Engineer",
            ),
            Employee(
                employee_id="SEARCH002",
                first_name="Jane",
                last_name="Doe",
                email="jane.doe@company.com",
                username="jane.doe",
                date_joined=date.today(),
                job_title="Product Manager",
            ),
            Employee(
                employee_id="SEARCH003",
                first_name="Bob",
                last_name="Johnson",
                email="bob.johnson@company.com",
                username="bob.johnson",
                date_joined=date.today(),
                job_title="Designer",
            ),
        ]

        db_session.add_all(search_employees)
        db_session.commit()

        # Test search by first name
        response = client.get("/api/v1/employees/search/John")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) >= 1
        assert any(emp["first_name"] == "John" for emp in data["items"])

        # Test search by email
        response = client.get("/api/v1/employees/search/jane.doe")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) >= 1
        assert any("jane.doe" in emp["email"] for emp in data["items"])

        # Test search by employee ID
        response = client.get("/api/v1/employees/search/SEARCH003")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) >= 1
        assert any(emp["employee_id"] == "SEARCH003" for emp in data["items"])

    def test_employee_with_relationships(
        self, client: TestClient, db_session, test_location, test_project
    ):
        """Test creating and retrieving employee with relationships"""
        employee_data = {
            "employee_id": "REL001",
            "first_name": "Relationship",
            "last_name": "Test",
            "email": "rel.test@company.com",
            "username": "rel.test",
            "date_joined": date.today().isoformat(),
            "base_location_id": str(test_location.id),
            "current_project_id": str(test_project.id),
        }

        response = client.post("/api/v1/employees/", json=employee_data)

        assert response.status_code == 201
        data = response.json()
        assert data["base_location_id"] == str(test_location.id)
        assert data["current_project_id"] == str(test_project.id)

        # Retrieve employee with relationships
        employee_id = data["id"]
        response = client.get(f"/api/v1/employees/{employee_id}?include_relations=true")

        assert response.status_code == 200
        data = response.json()
        assert "base_location" in data
        assert "project" in data
        assert data["base_location"]["name"] == test_location.name
        assert data["project"]["name"] == test_project.name

    def test_employee_status_change(
        self, client: TestClient, db_session, sample_employee_data
    ):
        """Test employee status changes"""
        # Create active employee
        employee = Employee(**sample_employee_data, date_joined=date.today())
        db_session.add(employee)
        db_session.commit()
        db_session.refresh(employee)

        # Deactivate employee
        update_data = {
            "status": EmployeeStatusEnum.INACTIVE.value,
            "termination_date": date.today().isoformat(),
            "termination_reason": "Resignation",
        }

        response = client.put(f"/api/v1/employees/{employee.id}", json=update_data)

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == EmployeeStatusEnum.INACTIVE.value
        assert data["termination_date"] is not None
        assert data["termination_reason"] == "Resignation"

    def test_employee_bulk_operations(self, client: TestClient):
        """Test bulk employee operations"""
        # Create multiple employees
        bulk_data = []
        for i in range(10):
            employee_data = {
                "employee_id": f"BULK{i:03d}",
                "first_name": f"Bulk{i}",
                "last_name": "Employee",
                "email": f"bulk{i}@company.com",
                "username": f"bulk.employee{i}",
                "date_joined": date.today().isoformat(),
            }
            bulk_data.append(employee_data)

        response = client.post("/api/v1/employees/bulk", json={"employees": bulk_data})

        assert response.status_code == 201
        data = response.json()
        assert "created" in data
        assert data["created"] == 10

    def test_employee_validation_edge_cases(self, client: TestClient):
        """Test various validation edge cases"""
        edge_cases = [
            # Future join date
            {
                "employee_id": "FUTURE001",
                "first_name": "Future",
                "last_name": "Employee",
                "email": "future@company.com",
                "username": "future.employee",
                "date_joined": "2030-01-01",
                "expected_status": 201,
            },
            # Very long names (at limits)
            {
                "employee_id": "LONG001",
                "first_name": "A" * 100,  # Max length
                "last_name": "B" * 100,  # Max length
                "email": "long@company.com",
                "username": "long.employee",
                "date_joined": date.today().isoformat(),
                "expected_status": 201,
            },
            # International characters
            {
                "employee_id": "INTL001",
                "first_name": "José",
                "last_name": "García-López",
                "email": "jose@company.com",
                "username": "jose.garcia",
                "date_joined": date.today().isoformat(),
                "expected_status": 201,
            },
            # Invalid employee ID format
            {
                "employee_id": "",  # Empty
                "first_name": "Invalid",
                "last_name": "Employee",
                "email": "invalid@company.com",
                "username": "invalid.employee",
                "date_joined": date.today().isoformat(),
                "expected_status": 422,
            },
        ]

        for case in edge_cases:
            expected_status = case.pop("expected_status")
            response = client.post("/api/v1/employees/", json=case)
            assert response.status_code == expected_status

    def test_employee_filtering(self, client: TestClient, db_session):
        """Test employee filtering by various criteria"""
        # Create employees with different attributes
        filter_employees = [
            Employee(
                employee_id="FILT001",
                first_name="Active",
                last_name="Employee",
                email="active@company.com",
                username="active.employee",
                date_joined=date.today(),
                status=EmployeeStatusEnum.ACTIVE,
                employment_type=EmploymentTypeEnum.FULL_TIME,
                is_manager=True,
            ),
            Employee(
                employee_id="FILT002",
                first_name="Inactive",
                last_name="Employee",
                email="inactive@company.com",
                username="inactive.employee",
                date_joined=date.today(),
                status=EmployeeStatusEnum.INACTIVE,
                employment_type=EmploymentTypeEnum.CONTRACT,
                is_manager=False,
            ),
            Employee(
                employee_id="FILT003",
                first_name="Part",
                last_name="Timer",
                email="parttimer@company.com",
                username="part.timer",
                date_joined=date.today(),
                status=EmployeeStatusEnum.ACTIVE,
                employment_type=EmploymentTypeEnum.PART_TIME,
                is_manager=False,
            ),
        ]

        db_session.add_all(filter_employees)
        db_session.commit()

        # Test filter by status
        response = client.get("/api/v1/employees/?status=ACTIVE")
        assert response.status_code == 200
        data = response.json()
        active_employees = [emp for emp in data["items"] if emp["status"] == "ACTIVE"]
        assert len(active_employees) >= 2

        # Test filter by employment type
        response = client.get("/api/v1/employees/?employment_type=FULL_TIME")
        assert response.status_code == 200
        data = response.json()
        fulltime_employees = [
            emp for emp in data["items"] if emp["employment_type"] == "FULL_TIME"
        ]
        assert len(fulltime_employees) >= 1

        # Test filter by manager flag
        response = client.get("/api/v1/employees/?is_manager=true")
        assert response.status_code == 200
        data = response.json()
        managers = [emp for emp in data["items"] if emp["is_manager"] == True]
        assert len(managers) >= 1

    def test_employee_statistics(self, client: TestClient, db_session):
        """Test employee statistics endpoint"""
        # Create employees for statistics
        stats_employees = []
        for i in range(20):
            employee = Employee(
                employee_id=f"STAT{i:03d}",
                first_name=f"Stats{i}",
                last_name="Employee",
                email=f"stats{i}@company.com",
                username=f"stats.employee{i}",
                date_joined=date.today(),
                status=(
                    EmployeeStatusEnum.ACTIVE if i < 15 else EmployeeStatusEnum.INACTIVE
                ),
                employment_type=(
                    EmploymentTypeEnum.FULL_TIME
                    if i < 10
                    else EmploymentTypeEnum.CONTRACT
                ),
                is_manager=(i % 5 == 0),
            )
            stats_employees.append(employee)

        db_session.add_all(stats_employees)
        db_session.commit()

        response = client.get("/api/v1/employees/stats/overview")

        assert response.status_code == 200
        data = response.json()
        assert "total_employees" in data
        assert "active_employees" in data
        assert "inactive_employees" in data
        assert "managers" in data
        assert "employment_types" in data
        assert data["total_employees"] >= 20
        assert data["active_employees"] >= 15
        assert data["inactive_employees"] >= 5

    def test_employee_error_handling(self, client: TestClient):
        """Test various error scenarios"""
        # Test malformed JSON
        response = client.post(
            "/api/v1/employees/",
            data="invalid json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422

        # Test invalid UUID format
        response = client.get("/api/v1/employees/invalid-uuid")
        assert response.status_code == 422

        # Test very large request
        huge_employee_data = {
            "employee_id": "HUGE001",
            "first_name": "Huge",
            "last_name": "Employee",
            "email": "huge@company.com",
            "username": "huge.employee",
            "date_joined": date.today().isoformat(),
            "bio": "A" * 10000,  # Very large bio
        }
        response = client.post("/api/v1/employees/", json=huge_employee_data)
        # Should either succeed or fail gracefully
        assert response.status_code in [201, 422, 413]
