"""
Comprehensive test cases for Project model.
Tests all fields, validations, relationships, lifecycle management, and edge cases.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.enums import LocationTypeEnum, ProjectStatusEnum
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project


class TestProjectModel:
    """Test Project model creation, validation, and business logic"""

    def test_create_minimal_project(self, db_session: Session):
        """Test creating project with minimal required fields"""
        project = Project(
            name="Minimal Project",
            project_code="MIN001",
            client_name="Test Client",
            start_date=date.today(),
        )

        db_session.add(project)
        db_session.commit()

        assert project.id is not None
        assert project.name == "Minimal Project"
        assert project.project_code == "MIN001"
        assert project.client_name == "Test Client"
        assert project.status == ProjectStatusEnum.PLANNING  # Default
        assert project.is_active is True
        assert project.is_billable is True
        assert project.current_team_size == 0
        assert project.currency == "USD"  # Default

    def test_create_complete_project(self, db_session: Session):
        """Test creating project with all fields populated"""
        # Create supporting entities
        manager = Employee(
            employee_id="PM001",
            first_name="Project",
            last_name="Manager",
            email="pm@company.com",
            username="project.manager",
            date_joined=date.today(),
            is_manager=True,
        )

        tech_lead = Employee(
            employee_id="TL001",
            first_name="Tech",
            last_name="Lead",
            email="techlead@company.com",
            username="tech.lead",
            date_joined=date.today(),
        )

        location = Location(
            name="Project Office",
            location_code="PRJ001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Project Street",
            city="Project City",
            state="Project State",
            postal_code="12345",
            country_id=uuid.uuid4(),
        )

        db_session.add_all([manager, tech_lead, location])
        db_session.flush()

        # Create complete project
        start_date = date(2024, 1, 15)
        end_date = date(2024, 12, 31)

        project = Project(
            name="Enterprise CRM System",
            project_code="CRM2024",
            description="Complete customer relationship management system with AI integration",
            client_name="Fortune 500 Corporation",
            client_contact_email="contact@fortune500.com",
            client_contact_phone="+1-555-123-4567",
            domain="Enterprise Software",
            start_date=start_date,
            planned_end_date=end_date,
            project_manager_id=manager.id,
            technical_lead_id=tech_lead.id,
            location_id=location.id,
            status=ProjectStatusEnum.ACTIVE,
            sow_document_url="https://docs.company.com/projects/crm2024/sow.pdf",
            contract_value=Decimal("2500000.00"),
            currency="USD",
            planned_team_size=25,
            current_team_size=15,
            is_active=True,
            is_billable=True,
        )

        db_session.add(project)
        db_session.commit()
        db_session.refresh(project)

        # Verify all fields are set correctly
        assert project.name == "Enterprise CRM System"
        assert project.project_code == "CRM2024"
        assert project.client_name == "Fortune 500 Corporation"
        assert project.domain == "Enterprise Software"
        assert project.start_date == start_date
        assert project.planned_end_date == end_date
        assert project.status == ProjectStatusEnum.ACTIVE
        assert project.contract_value == Decimal("2500000.00")
        assert project.planned_team_size == 25
        assert project.current_team_size == 15

        # Verify relationships
        assert project.project_manager.employee_id == "PM001"
        assert project.technical_lead.employee_id == "TL001"
        assert project.location.name == "Project Office"

    def test_project_unique_constraints(self, db_session: Session):
        """Test unique constraint on project_code"""
        # Create first project
        project1 = Project(
            name="Project A",
            project_code="PRJ001",
            client_name="Client A",
            start_date=date.today(),
        )
        db_session.add(project1)
        db_session.commit()

        # Try to create project with duplicate project_code
        with pytest.raises(IntegrityError):
            project2 = Project(
                name="Project B",
                project_code="PRJ001",  # Duplicate
                client_name="Client B",
                start_date=date.today(),
            )
            db_session.add(project2)
            db_session.commit()

    def test_project_status_lifecycle(self, db_session: Session):
        """Test project status transitions throughout lifecycle"""
        project = Project(
            name="Lifecycle Project",
            project_code="LFC001",
            client_name="Lifecycle Client",
            start_date=date.today(),
            status=ProjectStatusEnum.PLANNING,
        )
        db_session.add(project)
        db_session.commit()

        # Test status transitions
        status_transitions = [
            ProjectStatusEnum.PLANNING,
            ProjectStatusEnum.ACTIVE,
            ProjectStatusEnum.ON_HOLD,
            ProjectStatusEnum.ACTIVE,  # Resume from hold
            ProjectStatusEnum.COMPLETED,
        ]

        for status in status_transitions:
            project.status = status
            db_session.commit()
            assert project.status == status

        # Test project completion
        project.actual_end_date = date.today()
        db_session.commit()
        assert project.actual_end_date is not None

    def test_project_team_roles(self, db_session: Session):
        """Test all project team role assignments"""
        # Create team members
        team_members = []
        roles = [
            ("PM", "Project Manager"),
            ("TL", "Tech Lead"),
            ("PS", "Presales"),
            ("SL", "Sales Lead"),
            ("DH", "Delivery Head"),
        ]

        for code, title in roles:
            employee = Employee(
                employee_id=f"{code}001",
                first_name=title.split()[0],
                last_name=title.split()[-1],
                email=f"{code.lower()}@company.com",
                username=f"{code.lower()}.user",
                date_joined=date.today(),
                job_title=title,
            )
            team_members.append(employee)

        db_session.add_all(team_members)
        db_session.flush()

        # Create project with all role assignments
        project = Project(
            name="Full Team Project",
            project_code="FTM001",
            client_name="Full Team Client",
            start_date=date.today(),
            project_manager_id=team_members[0].id,
            technical_lead_id=team_members[1].id,
            presales_id=team_members[2].id,
            sales_id=team_members[3].id,
            delivery_head_id=team_members[4].id,
        )

        db_session.add(project)
        db_session.commit()
        db_session.refresh(project)

        # Verify all role assignments
        assert project.project_manager.employee_id == "PM001"
        assert project.technical_lead.employee_id == "TL001"
        assert project.presales.employee_id == "PS001"
        assert project.sales.employee_id == "SL001"
        assert project.delivery_head.employee_id == "DH001"

    def test_project_financial_fields(self, db_session: Session):
        """Test project financial information and different currencies"""
        financial_tests = [
            (Decimal("1000000.00"), "USD", "Million dollar project"),
            (Decimal("750000.50"), "EUR", "European project"),
            (Decimal("8500000.00"), "INR", "Indian project"),
            (Decimal("0.00"), "USD", "Pro-bono project"),
            (None, "USD", "TBD contract value"),
        ]

        for i, (value, currency, desc) in enumerate(financial_tests):
            project = Project(
                name=f"Financial Test {desc}",
                project_code=f"FIN{i:03d}",
                client_name=f"Financial Client {i}",
                start_date=date.today(),
                contract_value=value,
                currency=currency,
            )
            db_session.add(project)

        db_session.commit()

        # Verify financial information is stored correctly
        for i, (expected_value, expected_currency, _) in enumerate(financial_tests):
            project = (
                db_session.query(Project)
                .filter(Project.project_code == f"FIN{i:03d}")
                .first()
            )
            assert project.contract_value == expected_value
            assert project.currency == expected_currency

    def test_project_team_size_management(self, db_session: Session):
        """Test team size planning and tracking"""
        project = Project(
            name="Team Size Project",
            project_code="TSZ001",
            client_name="Team Size Client",
            start_date=date.today(),
            planned_team_size=20,
            current_team_size=0,
        )
        db_session.add(project)
        db_session.commit()

        # Simulate team growth
        team_growth = [5, 10, 15, 20, 18]  # Ramp up then slight reduction

        for size in team_growth:
            project.current_team_size = size
            db_session.commit()
            assert project.current_team_size == size

        # Test team size validations (business logic)
        assert (
            project.current_team_size <= project.planned_team_size + 5
        )  # Allow 5 person buffer

    def test_project_timeline_validation(self, db_session: Session):
        """Test project timeline and date validations"""
        start_date = date(2024, 1, 1)
        planned_end = date(2024, 6, 30)
        actual_end = date(2024, 7, 15)  # Delayed completion

        project = Project(
            name="Timeline Project",
            project_code="TML001",
            client_name="Timeline Client",
            start_date=start_date,
            planned_end_date=planned_end,
        )
        db_session.add(project)
        db_session.commit()

        # Test project duration calculation
        planned_duration = (planned_end - start_date).days
        assert planned_duration == 181  # Days in first half of 2024

        # Complete project with delay
        project.actual_end_date = actual_end
        project.status = ProjectStatusEnum.COMPLETED
        db_session.commit()

        actual_duration = (actual_end - start_date).days
        delay_days = (actual_end - planned_end).days

        assert actual_duration == 196
        assert delay_days == 15  # 15 days delayed

    def test_project_domain_categories(self, db_session: Session):
        """Test various project domains and categories"""
        domains = [
            "Web Development",
            "Mobile Applications",
            "Data Analytics",
            "Machine Learning",
            "Cloud Infrastructure",
            "Cybersecurity",
            "Enterprise Software",
            "E-commerce",
            "FinTech",
            "HealthTech",
            "EdTech",
            "IoT Solutions",
        ]

        projects = []
        for i, domain in enumerate(domains):
            project = Project(
                name=f"{domain} Project",
                project_code=f"DOM{i:03d}",
                client_name=f"{domain} Client",
                start_date=date.today(),
                domain=domain,
            )
            projects.append(project)

        db_session.add_all(projects)
        db_session.commit()

        # Verify domains are stored correctly
        for i, expected_domain in enumerate(domains):
            project = (
                db_session.query(Project)
                .filter(Project.project_code == f"DOM{i:03d}")
                .first()
            )
            assert project.domain == expected_domain

    def test_project_client_information(self, db_session: Session):
        """Test client contact information storage"""
        client_tests = [
            {
                "name": "Enterprise Corp",
                "email": "contact@enterprise.com",
                "phone": "+1-555-123-4567",
            },
            {
                "name": "Global Solutions Ltd",
                "email": "info@globalsolutions.co.uk",
                "phone": "+44-20-7946-0958",
            },
            {
                "name": "Tech Innovators Pvt Ltd",
                "email": "projects@techinnovators.in",
                "phone": "+91-11-2345-6789",
            },
            {
                "name": "Startup Inc",
                "email": None,  # No email
                "phone": None,  # No phone
            },
        ]

        for i, client in enumerate(client_tests):
            project = Project(
                name=f"Project for {client['name']}",
                project_code=f"CLI{i:03d}",
                client_name=client["name"],
                client_contact_email=client["email"],
                client_contact_phone=client["phone"],
                start_date=date.today(),
            )
            db_session.add(project)

        db_session.commit()

        # Verify client information is stored correctly
        for i, expected_client in enumerate(client_tests):
            project = (
                db_session.query(Project)
                .filter(Project.project_code == f"CLI{i:03d}")
                .first()
            )
            assert project.client_name == expected_client["name"]
            assert project.client_contact_email == expected_client["email"]
            assert project.client_contact_phone == expected_client["phone"]

    def test_project_document_management(self, db_session: Session):
        """Test project document URLs and file management"""
        document_tests = [
            "https://docs.company.com/projects/proj1/sow.pdf",
            "https://drive.google.com/file/d/1234567890/sow-document",
            "https://sharepoint.company.com/sites/projects/sow_v2.docx",
            "ftp://files.company.com/projects/statements/sow.doc",
            None,  # No SOW document
        ]

        for i, doc_url in enumerate(document_tests):
            project = Project(
                name=f"Document Project {i}",
                project_code=f"DOC{i:03d}",
                client_name=f"Document Client {i}",
                start_date=date.today(),
                sow_document_url=doc_url,
            )
            db_session.add(project)

        db_session.commit()

        # Verify document URLs are stored correctly
        for i, expected_url in enumerate(document_tests):
            project = (
                db_session.query(Project)
                .filter(Project.project_code == f"DOC{i:03d}")
                .first()
            )
            assert project.sow_document_url == expected_url

    def test_project_status_combinations(self, db_session: Session):
        """Test all project status and active/billable combinations"""
        status_combinations = [
            (ProjectStatusEnum.PLANNING, True, True),
            (ProjectStatusEnum.ACTIVE, True, True),
            (ProjectStatusEnum.ON_HOLD, True, False),  # On hold, not billable
            (ProjectStatusEnum.COMPLETED, False, True),  # Completed, inactive
            (
                ProjectStatusEnum.CANCELLED,
                False,
                False,
            ),  # Cancelled, inactive, not billable
        ]

        for i, (status, is_active, is_billable) in enumerate(status_combinations):
            project = Project(
                name=f"Status Test {status.value}",
                project_code=f"STA{i:03d}",
                client_name=f"Status Client {i}",
                start_date=date.today(),
                status=status,
                is_active=is_active,
                is_billable=is_billable,
            )
            db_session.add(project)

        db_session.commit()

        # Verify status combinations are stored correctly
        for i, (expected_status, expected_active, expected_billable) in enumerate(
            status_combinations
        ):
            project = (
                db_session.query(Project)
                .filter(Project.project_code == f"STA{i:03d}")
                .first()
            )
            assert project.status == expected_status
            assert project.is_active == expected_active
            assert project.is_billable == expected_billable

    def test_project_audit_fields(self, db_session: Session):
        """Test audit trail fields and timestamps"""
        creator = Employee(
            employee_id="CRT001",
            first_name="Project",
            last_name="Creator",
            email="creator@company.com",
            username="project.creator",
            date_joined=date.today(),
        )
        db_session.add(creator)
        db_session.flush()

        before_create = datetime.now(UTC)

        project = Project(
            name="Audit Test Project",
            project_code="AUD001",
            client_name="Audit Client",
            start_date=date.today(),
            created_by=creator.id,
        )
        db_session.add(project)
        db_session.commit()

        after_create = datetime.now(UTC)

        # Verify creation timestamps and creator
        assert before_create <= project.created_at <= after_create
        assert before_create <= project.updated_at <= after_create
        assert project.created_by_user.employee_id == "CRT001"

        # Test update timestamp
        original_updated_at = project.updated_at
        project.name = "Updated Project Name"
        db_session.commit()

        assert project.updated_at > original_updated_at

    def test_project_edge_cases(self, db_session: Session):
        """Test edge cases and boundary conditions"""
        # Test project with very long names and descriptions
        long_project = Project(
            name="A" * 255,  # Max length
            project_code="LONG01",
            description="B" * 5000,  # Very long description
            client_name="C" * 255,  # Max length
            start_date=date.today(),
            contract_value=Decimal("999999999999999.99"),  # Max decimal value
        )
        db_session.add(long_project)

        # Test project with minimum date values
        old_project = Project(
            name="Historical Project",
            project_code="HIST01",
            client_name="Historical Client",
            start_date=date(1990, 1, 1),
            planned_end_date=date(1990, 12, 31),
            actual_end_date=date(1991, 1, 15),
        )
        db_session.add(old_project)

        # Test project with future dates
        future_project = Project(
            name="Future Project",
            project_code="FUT001",
            client_name="Future Client",
            start_date=date(2030, 1, 1),
            planned_end_date=date(2030, 12, 31),
        )
        db_session.add(future_project)

        db_session.commit()

        # Verify edge cases are handled correctly
        assert len(long_project.name) == 255
        assert long_project.contract_value == Decimal("999999999999999.99")
        assert old_project.start_date.year == 1990
        assert future_project.start_date.year == 2030

    def test_project_bulk_operations(self, db_session: Session):
        """Test bulk project creation and operations"""
        projects = []
        for i in range(100):
            project = Project(
                name=f"Bulk Project {i}",
                project_code=f"BLK{i:03d}",
                client_name=f"Client {i}",
                start_date=date.today(),
                contract_value=Decimal(str(100000 + i * 1000)),
                planned_team_size=5 + (i % 10),
                domain=["Web", "Mobile", "Data", "AI", "Cloud"][i % 5],
            )
            projects.append(project)

        db_session.add_all(projects)
        db_session.commit()

        # Verify all projects were created
        count = (
            db_session.query(Project).filter(Project.project_code.like("BLK%")).count()
        )
        assert count == 100

        # Test bulk status update
        db_session.query(Project).filter(
            Project.project_code.like("BLK%"), Project.contract_value > 150000
        ).update({Project.status: ProjectStatusEnum.ACTIVE})
        db_session.commit()

        # Verify bulk update
        active_count = (
            db_session.query(Project)
            .filter(
                Project.project_code.like("BLK%"),
                Project.status == ProjectStatusEnum.ACTIVE,
            )
            .count()
        )
        assert active_count > 0  # Should have some active projects

    def test_project_employee_assignments(self, db_session: Session):
        """Test project-employee relationships"""
        # Create project
        project = Project(
            name="Team Assignment Project",
            project_code="TAP001",
            client_name="Assignment Client",
            start_date=date.today(),
            planned_team_size=10,
        )
        db_session.add(project)
        db_session.flush()

        # Create employees and assign to project
        employees = []
        for i in range(8):
            employee = Employee(
                employee_id=f"PROJ{i:03d}",
                first_name=f"Employee{i}",
                last_name="ProjectTest",
                email=f"proj{i}@company.com",
                username=f"proj.employee{i}",
                date_joined=date.today(),
                current_project_id=project.id,
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()
        db_session.refresh(project)

        # Update current team size to match assignments
        project.current_team_size = len(employees)
        db_session.commit()

        # Verify project-employee relationships
        assert len(project.employees) == 8
        assert project.current_team_size == 8
        assert project.current_team_size <= project.planned_team_size

        for employee in project.employees:
            assert employee.current_project_id == project.id
            assert employee.project.name == "Team Assignment Project"
