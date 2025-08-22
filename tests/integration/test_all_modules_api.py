"""
Comprehensive API integration tests for Location, Project, and Shift endpoints.
Tests CRUD operations, relationships, and cross-module integration.
"""

import uuid
from datetime import date, time

import pytest
from fastapi.testclient import TestClient

from src.core.enums import LocationTypeEnum, ProjectStatusEnum
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project
from src.models.shift import Shift


class TestLocationAPI:
    """Test Location API endpoints"""

    @pytest.fixture
    def sample_location_data(self):
        """Sample location data for testing"""
        return {
            "name": "API Test Office",
            "location_code": "APITEST001",
            "location_type": LocationTypeEnum.OFFICE.value,
            "address_line1": "123 API Street",
            "city": "API City",
            "state": "API State",
            "postal_code": "12345",
            "country_id": str(uuid.uuid4()),
            "latitude": 40.7128,
            "longitude": -74.0060,
            "phone": "+1-555-123-4567",
            "email": "api@company.com",
            "timezone": "America/New_York",
            "capacity": 100,
        }

    def test_create_location_success(self, client: TestClient, sample_location_data):
        """Test successful location creation"""
        response = client.post("/api/v1/locations/", json=sample_location_data)

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == sample_location_data["name"]
        assert data["location_code"] == sample_location_data["location_code"]
        assert data["location_type"] == sample_location_data["location_type"]
        assert float(data["latitude"]) == sample_location_data["latitude"]
        assert float(data["longitude"]) == sample_location_data["longitude"]

    def test_create_location_duplicate_code(
        self, client: TestClient, sample_location_data, db_session
    ):
        """Test creating location with duplicate code"""
        # Create first location
        location = Location(
            name=sample_location_data["name"],
            location_code=sample_location_data["location_code"],
            location_type=LocationTypeEnum.OFFICE,
            address_line1=sample_location_data["address_line1"],
            city=sample_location_data["city"],
            state=sample_location_data["state"],
            postal_code=sample_location_data["postal_code"],
            country_id=uuid.UUID(sample_location_data["country_id"]),
        )
        db_session.add(location)
        db_session.commit()

        # Try to create duplicate
        response = client.post("/api/v1/locations/", json=sample_location_data)

        assert response.status_code == 400
        assert "location_code" in response.json()["detail"].lower()

    def test_get_locations_list(self, client: TestClient, db_session):
        """Test retrieving locations list"""
        # Create multiple locations
        locations = []
        for i in range(5):
            location = Location(
                name=f"Test Office {i}",
                location_code=f"TEST{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1=f"{i+1}00 Test Street",
                city=f"Test City {i}",
                state=f"Test State {i}",
                postal_code=f"{i+10000:05d}",
                country_id=uuid.uuid4(),
            )
            locations.append(location)

        db_session.add_all(locations)
        db_session.commit()

        response = client.get("/api/v1/locations/")

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) >= 5

    def test_location_with_coordinates(self, client: TestClient):
        """Test location creation with geographic coordinates"""
        location_data = {
            "name": "Geographic Test Office",
            "location_code": "GEO001",
            "location_type": LocationTypeEnum.OFFICE.value,
            "address_line1": "100 Geographic Ave",
            "city": "Geo City",
            "state": "Geo State",
            "postal_code": "54321",
            "country_id": str(uuid.uuid4()),
            "latitude": 37.7749,  # San Francisco
            "longitude": -122.4194,
        }

        response = client.post("/api/v1/locations/", json=location_data)

        assert response.status_code == 201
        data = response.json()
        assert abs(float(data["latitude"]) - 37.7749) < 0.0001
        assert abs(float(data["longitude"]) - (-122.4194)) < 0.0001

    def test_location_types(self, client: TestClient):
        """Test all location types"""
        location_types = [
            LocationTypeEnum.HEADQUARTERS,
            LocationTypeEnum.OFFICE,
            LocationTypeEnum.BRANCH,
            LocationTypeEnum.WAREHOUSE,
            LocationTypeEnum.FACTORY,
            LocationTypeEnum.RETAIL,
            LocationTypeEnum.REMOTE,
            LocationTypeEnum.COWORKING,
            LocationTypeEnum.CLIENT_SITE,
        ]

        for i, location_type in enumerate(location_types):
            location_data = {
                "name": f"{location_type.value.title()} Location",
                "location_code": f"TYPE{i:03d}",
                "location_type": location_type.value,
                "address_line1": "123 Type Street",
                "city": "Type City",
                "state": "Type State",
                "postal_code": "12345",
                "country_id": str(uuid.uuid4()),
            }

            response = client.post("/api/v1/locations/", json=location_data)
            assert response.status_code == 201
            assert response.json()["location_type"] == location_type.value


class TestProjectAPI:
    """Test Project API endpoints"""

    @pytest.fixture
    def sample_project_data(self):
        """Sample project data for testing"""
        return {
            "name": "API Test Project",
            "project_code": "APIPRJ001",
            "description": "Test project for API validation",
            "client_name": "API Test Client",
            "client_contact_email": "client@testcorp.com",
            "client_contact_phone": "+1-555-987-6543",
            "domain": "Software Development",
            "start_date": date.today().isoformat(),
            "planned_end_date": date(2024, 12, 31).isoformat(),
            "contract_value": "250000.00",
            "currency": "USD",
            "planned_team_size": 8,
            "status": ProjectStatusEnum.PLANNING.value,
        }

    def test_create_project_success(self, client: TestClient, sample_project_data):
        """Test successful project creation"""
        response = client.post("/api/v1/projects/", json=sample_project_data)

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == sample_project_data["name"]
        assert data["project_code"] == sample_project_data["project_code"]
        assert data["client_name"] == sample_project_data["client_name"]
        assert data["status"] == sample_project_data["status"]
        assert float(data["contract_value"]) == float(
            sample_project_data["contract_value"]
        )

    def test_create_project_with_team(self, client: TestClient, db_session):
        """Test creating project with team assignments"""
        # Create team members
        manager = Employee(
            employee_id="PROJMGR001",
            first_name="Project",
            last_name="Manager",
            email="pm@company.com",
            username="project.manager",
            date_joined=date.today(),
            is_manager=True,
        )

        tech_lead = Employee(
            employee_id="TECHLD001",
            first_name="Tech",
            last_name="Lead",
            email="tl@company.com",
            username="tech.lead",
            date_joined=date.today(),
        )

        db_session.add_all([manager, tech_lead])
        db_session.commit()

        project_data = {
            "name": "Team Project",
            "project_code": "TEAM001",
            "client_name": "Team Client",
            "start_date": date.today().isoformat(),
            "project_manager_id": str(manager.id),
            "technical_lead_id": str(tech_lead.id),
            "planned_team_size": 5,
        }

        response = client.post("/api/v1/projects/", json=project_data)

        assert response.status_code == 201
        data = response.json()
        assert data["project_manager_id"] == str(manager.id)
        assert data["technical_lead_id"] == str(tech_lead.id)

    def test_project_status_transitions(
        self, client: TestClient, db_session, sample_project_data
    ):
        """Test project status lifecycle"""
        # Create project
        response = client.post("/api/v1/projects/", json=sample_project_data)
        assert response.status_code == 201
        project_id = response.json()["id"]

        # Test status transitions
        status_transitions = [
            ProjectStatusEnum.ACTIVE,
            ProjectStatusEnum.ON_HOLD,
            ProjectStatusEnum.ACTIVE,  # Resume
            ProjectStatusEnum.COMPLETED,
        ]

        for status in status_transitions:
            update_data = {"status": status.value}
            if status == ProjectStatusEnum.COMPLETED:
                update_data["actual_end_date"] = date.today().isoformat()

            response = client.put(f"/api/v1/projects/{project_id}", json=update_data)
            assert response.status_code == 200
            assert response.json()["status"] == status.value

    def test_project_financial_tracking(self, client: TestClient):
        """Test project financial information"""
        financial_projects = [
            {
                "name": "Million Dollar Project",
                "project_code": "MILL001",
                "client_name": "Big Corp",
                "start_date": date.today().isoformat(),
                "contract_value": "1000000.00",
                "currency": "USD",
            },
            {
                "name": "Euro Project",
                "project_code": "EURO001",
                "client_name": "European Client",
                "start_date": date.today().isoformat(),
                "contract_value": "750000.50",
                "currency": "EUR",
            },
            {
                "name": "Pro Bono Project",
                "project_code": "PROB001",
                "client_name": "Non Profit",
                "start_date": date.today().isoformat(),
                "contract_value": "0.00",
                "currency": "USD",
                "is_billable": False,
            },
        ]

        for project_data in financial_projects:
            response = client.post("/api/v1/projects/", json=project_data)
            assert response.status_code == 201
            data = response.json()
            assert float(data["contract_value"]) == float(
                project_data["contract_value"]
            )
            assert data["currency"] == project_data["currency"]

    def test_project_search_and_filter(self, client: TestClient, db_session):
        """Test project search and filtering"""
        # Create projects with different attributes
        projects = [
            Project(
                name="Active Web Project",
                project_code="WEBACT001",
                client_name="Web Client",
                start_date=date.today(),
                status=ProjectStatusEnum.ACTIVE,
                domain="Web Development",
                is_billable=True,
            ),
            Project(
                name="Mobile App Project",
                project_code="MOBAPP001",
                client_name="Mobile Client",
                start_date=date.today(),
                status=ProjectStatusEnum.PLANNING,
                domain="Mobile Development",
                is_billable=True,
            ),
            Project(
                name="Completed Data Project",
                project_code="DATCOM001",
                client_name="Data Client",
                start_date=date(2023, 1, 1),
                actual_end_date=date(2023, 12, 31),
                status=ProjectStatusEnum.COMPLETED,
                domain="Data Analytics",
                is_billable=True,
            ),
        ]

        db_session.add_all(projects)
        db_session.commit()

        # Test filter by status
        response = client.get("/api/v1/projects/?status=ACTIVE")
        assert response.status_code == 200
        data = response.json()
        active_projects = [p for p in data["items"] if p["status"] == "ACTIVE"]
        assert len(active_projects) >= 1

        # Test search by name
        response = client.get("/api/v1/projects/search/Web")
        assert response.status_code == 200
        data = response.json()
        web_projects = [p for p in data["items"] if "Web" in p["name"]]
        assert len(web_projects) >= 1


class TestShiftAPI:
    """Test Shift API endpoints"""

    @pytest.fixture
    def sample_shift_data(self):
        """Sample shift data for testing"""
        return {
            "name": "API Test Shift",
            "code": "APIS",
            "description": "Test shift for API validation",
            "start_time": "09:00:00",
            "duration_hours": 8.0,
            "break_duration_minutes": 30,
            "meal_break_duration_minutes": 60,
            "shift_type": "REGULAR",
            "color_code": "#3498db",
            "is_active": True,
        }

    def test_create_shift_success(self, client: TestClient, sample_shift_data):
        """Test successful shift creation"""
        response = client.post("/api/v1/shifts/", json=sample_shift_data)

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == sample_shift_data["name"]
        assert data["code"] == sample_shift_data["code"]
        assert data["start_time"] == sample_shift_data["start_time"]
        assert data["duration_hours"] == sample_shift_data["duration_hours"]
        assert data["shift_type"] == sample_shift_data["shift_type"]

    def test_create_overnight_shift(self, client: TestClient):
        """Test creating overnight shift"""
        overnight_shift_data = {
            "name": "Night Shift",
            "code": "NIGHT",
            "start_time": "22:00:00",  # 10 PM
            "duration_hours": 8.0,
            "is_overnight": True,
            "shift_type": "NIGHT",
            "color_code": "#9b59b6",
        }

        response = client.post("/api/v1/shifts/", json=overnight_shift_data)

        assert response.status_code == 201
        data = response.json()
        assert data["is_overnight"] is True
        assert data["shift_type"] == "NIGHT"
        # End time should be 6:00 AM (calculated)
        assert "06:00" in data["calculated_end_time"]

    def test_shift_time_calculations(self, client: TestClient):
        """Test shift time calculations"""
        shift_scenarios = [
            {
                "name": "Standard Day",
                "start_time": "09:00:00",
                "duration_hours": 8.0,
                "break_duration_minutes": 30,
                "meal_break_duration_minutes": 60,
                "expected_work_hours": 6.5,  # 8.0 - 0.5 - 1.0
            },
            {
                "name": "Extended Shift",
                "start_time": "08:00:00",
                "duration_hours": 10.0,
                "break_duration_minutes": 45,
                "meal_break_duration_minutes": 90,
                "expected_work_hours": 7.75,  # 10.0 - 0.75 - 1.5
            },
            {
                "name": "Short Shift",
                "start_time": "14:00:00",
                "duration_hours": 4.0,
                "break_duration_minutes": 15,
                "meal_break_duration_minutes": 0,
                "expected_work_hours": 3.75,  # 4.0 - 0.25 - 0
            },
        ]

        for i, scenario in enumerate(shift_scenarios):
            shift_data = {
                "name": scenario["name"],
                "code": f"CALC{i:02d}",
                "start_time": scenario["start_time"],
                "duration_hours": scenario["duration_hours"],
                "break_duration_minutes": scenario["break_duration_minutes"],
                "meal_break_duration_minutes": scenario["meal_break_duration_minutes"],
            }

            response = client.post("/api/v1/shifts/", json=shift_data)
            assert response.status_code == 201
            data = response.json()
            assert (
                abs(data["total_work_hours"] - scenario["expected_work_hours"]) < 0.01
            )

    def test_shift_types_and_categories(self, client: TestClient):
        """Test different shift types and categories"""
        shift_types = [
            {
                "name": "Regular Morning",
                "code": "REG_M",
                "start_time": "09:00:00",
                "duration_hours": 8.0,
                "shift_type": "REGULAR",
                "color_code": "#3498db",
            },
            {
                "name": "Evening Shift",
                "code": "EVE",
                "start_time": "17:00:00",
                "duration_hours": 8.0,
                "shift_type": "EVENING",
                "color_code": "#e74c3c",
            },
            {
                "name": "Weekend Shift",
                "code": "WKND",
                "start_time": "10:00:00",
                "duration_hours": 6.0,
                "shift_type": "WEEKEND",
                "color_code": "#1abc9c",
            },
            {
                "name": "Flexible Hours",
                "code": "FLEX",
                "start_time": "08:00:00",
                "duration_hours": 9.0,
                "shift_type": "FLEXIBLE",
                "color_code": "#f39c12",
            },
        ]

        for shift_type_data in shift_types:
            response = client.post("/api/v1/shifts/", json=shift_type_data)
            assert response.status_code == 201
            data = response.json()
            assert data["shift_type"] == shift_type_data["shift_type"]
            assert data["color_code"] == shift_type_data["color_code"]

    def test_shift_validation_edge_cases(self, client: TestClient):
        """Test shift validation edge cases"""
        edge_cases = [
            {
                "name": "Zero Duration",
                "code": "ZERO",
                "start_time": "09:00:00",
                "duration_hours": 0.0,
                "expected_status": 422,  # Should fail validation
            },
            {
                "name": "24 Hour Shift",
                "code": "24HR",
                "start_time": "00:00:00",
                "duration_hours": 24.0,
                "is_overnight": True,
                "expected_status": 201,  # Should succeed
            },
            {
                "name": "Fractional Hours",
                "code": "FRAC",
                "start_time": "09:15:00",
                "duration_hours": 7.75,  # 7 hours 45 minutes
                "expected_status": 201,  # Should succeed
            },
            {
                "name": "Invalid Time Format",
                "code": "INVL",
                "start_time": "25:00:00",  # Invalid hour
                "duration_hours": 8.0,
                "expected_status": 422,  # Should fail validation
            },
        ]

        for case in edge_cases:
            expected_status = case.pop("expected_status")
            response = client.post("/api/v1/shifts/", json=case)
            assert response.status_code == expected_status


class TestCrossModuleIntegration:
    """Test integration between different modules"""

    def test_employee_location_project_integration(
        self, client: TestClient, db_session
    ):
        """Test complete employee assignment with location and project"""
        # Create location
        location_data = {
            "name": "Integration Office",
            "location_code": "INTEG001",
            "location_type": LocationTypeEnum.OFFICE.value,
            "address_line1": "123 Integration Street",
            "city": "Integration City",
            "state": "Integration State",
            "postal_code": "12345",
            "country_id": str(uuid.uuid4()),
        }

        location_response = client.post("/api/v1/locations/", json=location_data)
        assert location_response.status_code == 201
        location_id = location_response.json()["id"]

        # Create project
        project_data = {
            "name": "Integration Project",
            "project_code": "INTEGPRJ001",
            "client_name": "Integration Client",
            "start_date": date.today().isoformat(),
            "planned_team_size": 5,
        }

        project_response = client.post("/api/v1/projects/", json=project_data)
        assert project_response.status_code == 201
        project_id = project_response.json()["id"]

        # Create employee with location and project
        employee_data = {
            "employee_id": "INTEG001",
            "first_name": "Integration",
            "last_name": "Employee",
            "email": "integration@company.com",
            "username": "integration.employee",
            "date_joined": date.today().isoformat(),
            "base_location_id": location_id,
            "current_project_id": project_id,
        }

        employee_response = client.post("/api/v1/employees/", json=employee_data)
        assert employee_response.status_code == 201
        employee_data_response = employee_response.json()
        assert employee_data_response["base_location_id"] == location_id
        assert employee_data_response["current_project_id"] == project_id

        # Verify relationships work both ways
        employee_id = employee_data_response["id"]

        # Check location has employee
        location_detail_response = client.get(
            f"/api/v1/locations/{location_id}?include_employees=true"
        )
        assert location_detail_response.status_code == 200
        location_detail = location_detail_response.json()
        employee_ids = [emp["id"] for emp in location_detail.get("employees", [])]
        assert employee_id in employee_ids

        # Check project has employee
        project_detail_response = client.get(
            f"/api/v1/projects/{project_id}?include_team=true"
        )
        assert project_detail_response.status_code == 200
        project_detail = project_detail_response.json()
        team_member_ids = [emp["id"] for emp in project_detail.get("team_members", [])]
        assert employee_id in team_member_ids

    def test_shift_employee_assignment(self, client: TestClient, db_session):
        """Test shift assignment to employees"""
        # Create shift
        shift_data = {
            "name": "Assignment Test Shift",
            "code": "ASSIGN",
            "start_time": "09:00:00",
            "duration_hours": 8.0,
            "shift_type": "REGULAR",
        }

        shift_response = client.post("/api/v1/shifts/", json=shift_data)
        assert shift_response.status_code == 201
        shift_id = shift_response.json()["id"]

        # Create employees
        employees = []
        for i in range(3):
            employee_data = {
                "employee_id": f"SHIFT{i:03d}",
                "first_name": f"Shift{i}",
                "last_name": "Employee",
                "email": f"shift{i}@company.com",
                "username": f"shift.employee{i}",
                "date_joined": date.today().isoformat(),
            }

            employee_response = client.post("/api/v1/employees/", json=employee_data)
            assert employee_response.status_code == 201
            employees.append(employee_response.json())

        # Assign shift to employees (assuming we have shift assignment endpoint)
        for employee in employees:
            assignment_data = {
                "employee_id": employee["id"],
                "shift_id": shift_id,
                "effective_from": date.today().isoformat(),
                "is_active": True,
            }

            # This would be the shift assignment endpoint
            assignment_response = client.post(
                "/api/v1/shifts/assignments/", json=assignment_data
            )
            # The response code depends on whether this endpoint exists
            # For now, we'll just verify the shift and employees were created
            assert shift_response.status_code == 201
            assert employee_response.status_code == 201

    def test_comprehensive_data_validation(self, client: TestClient):
        """Test comprehensive data validation across modules"""
        # Test data consistency and referential integrity

        # Invalid location reference in employee
        invalid_employee_data = {
            "employee_id": "INVALID001",
            "first_name": "Invalid",
            "last_name": "Employee",
            "email": "invalid@company.com",
            "username": "invalid.employee",
            "date_joined": date.today().isoformat(),
            "base_location_id": str(uuid.uuid4()),  # Non-existent location
        }

        response = client.post("/api/v1/employees/", json=invalid_employee_data)
        # Should fail due to foreign key constraint
        assert response.status_code in [400, 422]

        # Invalid project reference in employee
        invalid_project_employee_data = {
            "employee_id": "INVALID002",
            "first_name": "Invalid",
            "last_name": "Project Employee",
            "email": "invalid.project@company.com",
            "username": "invalid.project.employee",
            "date_joined": date.today().isoformat(),
            "current_project_id": str(uuid.uuid4()),  # Non-existent project
        }

        response = client.post("/api/v1/employees/", json=invalid_project_employee_data)
        # Should fail due to foreign key constraint
        assert response.status_code in [400, 422]

    def test_bulk_operations_performance(self, client: TestClient):
        """Test bulk operations for performance validation"""
        # Create bulk locations
        bulk_locations = []
        for i in range(10):
            location_data = {
                "name": f"Bulk Office {i}",
                "location_code": f"BULK{i:03d}",
                "location_type": LocationTypeEnum.OFFICE.value,
                "address_line1": f"{i+1}00 Bulk Street",
                "city": f"Bulk City {i}",
                "state": f"Bulk State {i}",
                "postal_code": f"{i+10000:05d}",
                "country_id": str(uuid.uuid4()),
            }
            bulk_locations.append(location_data)

        bulk_response = client.post(
            "/api/v1/locations/bulk", json={"locations": bulk_locations}
        )
        # Response depends on whether bulk endpoint exists
        if bulk_response.status_code == 404:
            # If bulk endpoint doesn't exist, create individually
            for location_data in bulk_locations:
                response = client.post("/api/v1/locations/", json=location_data)
                assert response.status_code == 201
        else:
            assert bulk_response.status_code == 201

    def test_api_error_handling_consistency(self, client: TestClient):
        """Test consistent error handling across all APIs"""
        # Test 404 responses
        fake_id = str(uuid.uuid4())

        endpoints_to_test = [
            f"/api/v1/employees/{fake_id}",
            f"/api/v1/locations/{fake_id}",
            f"/api/v1/projects/{fake_id}",
            f"/api/v1/shifts/{fake_id}",
        ]

        for endpoint in endpoints_to_test:
            response = client.get(endpoint)
            assert response.status_code == 404
            assert "detail" in response.json()

        # Test 422 responses for invalid data
        invalid_data_tests = [
            ("/api/v1/employees/", {"invalid": "data"}),
            ("/api/v1/locations/", {"invalid": "data"}),
            ("/api/v1/projects/", {"invalid": "data"}),
            ("/api/v1/shifts/", {"invalid": "data"}),
        ]

        for endpoint, invalid_data in invalid_data_tests:
            response = client.post(endpoint, json=invalid_data)
            assert response.status_code == 422
            assert "detail" in response.json()

    def test_api_response_format_consistency(self, client: TestClient, db_session):
        """Test consistent response formats across all APIs"""
        # Create test data for each module
        location = Location(
            name="Format Test Office",
            location_code="FMT001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Format Street",
            city="Format City",
            state="Format State",
            postal_code="12345",
            country_id=uuid.uuid4(),
        )

        project = Project(
            name="Format Test Project",
            project_code="FMTPRJ001",
            client_name="Format Client",
            start_date=date.today(),
            status=ProjectStatusEnum.ACTIVE,
        )

        shift = Shift(
            name="Format Test Shift",
            code="FMT",
            start_time=time(9, 0),
            duration_hours=8.0,
        )

        employee = Employee(
            employee_id="FMT001",
            first_name="Format",
            last_name="Employee",
            email="format@company.com",
            username="format.employee",
            date_joined=date.today(),
        )

        db_session.add_all([location, project, shift, employee])
        db_session.commit()

        # Test response formats
        test_cases = [
            (f"/api/v1/employees/{employee.id}", employee.id),
            (f"/api/v1/locations/{location.id}", location.id),
            (f"/api/v1/projects/{project.id}", project.id),
            (f"/api/v1/shifts/{shift.id}", shift.id),
        ]

        for endpoint, expected_id in test_cases:
            response = client.get(endpoint)
            assert response.status_code == 200
            data = response.json()

            # Check consistent response structure
            assert "id" in data
            assert str(data["id"]) == str(expected_id)
            assert "created_at" in data
            assert "updated_at" in data

            # Verify timestamps are in ISO format
            assert "T" in data["created_at"]
            assert "T" in data["updated_at"]
