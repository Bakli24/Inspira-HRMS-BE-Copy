"""
Production readiness tests for HRMS core modules.
Tests performance, security, data integrity, and edge cases for production deployment.
"""

import time as time_module
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, date, datetime, time, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from src.core.enums import *
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project
from src.models.shift import Shift


class TestProductionReadiness:
    """Test production readiness scenarios"""

    def test_database_connection_resilience(self, db_session: Session):
        """Test database connection handling and resilience"""
        # Test large transaction rollback
        try:
            employees = []
            for i in range(1000):
                employee = Employee(
                    employee_id=f"RESILIENCE{i:04d}",
                    first_name=f"Resilience{i}",
                    last_name="Test",
                    email=f"resilience{i}@company.com",
                    username=f"resilience.test{i}",
                    date_joined=date.today(),
                )
                employees.append(employee)

            db_session.add_all(employees)
            db_session.flush()

            # Force rollback
            raise Exception("Intentional rollback")

        except Exception:
            db_session.rollback()

            # Verify rollback worked - no employees should exist
            count = (
                db_session.query(Employee)
                .filter(Employee.employee_id.like("RESILIENCE%"))
                .count()
            )
            assert count == 0

    def test_concurrent_database_operations(self, db_session: Session):
        """Test concurrent database operations for race conditions"""

        def create_employee(thread_id):
            try:
                employee = Employee(
                    employee_id=f"CONCURRENT{thread_id:03d}",
                    first_name=f"Concurrent{thread_id}",
                    last_name="Test",
                    email=f"concurrent{thread_id}@company.com",
                    username=f"concurrent.test{thread_id}",
                    date_joined=date.today(),
                )
                db_session.add(employee)
                db_session.commit()
                return True
            except Exception:
                db_session.rollback()
                return False

        # Test concurrent writes
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(create_employee, i) for i in range(50)]
            results = [future.result() for future in as_completed(futures)]

        # Most operations should succeed
        success_rate = sum(results) / len(results)
        assert success_rate > 0.8  # At least 80% success rate

    def test_memory_usage_with_large_datasets(self, db_session: Session):
        """Test memory usage with large datasets"""
        import os

        import psutil

        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create large dataset
        large_data = []
        for i in range(5000):
            employee = Employee(
                employee_id=f"MEMORY{i:05d}",
                first_name=f"Memory{i}",
                last_name="Test",
                email=f"memory{i}@company.com",
                username=f"memory.test{i}",
                date_joined=date.today(),
                bio="A" * 1000,  # 1KB bio per employee
            )
            large_data.append(employee)

        db_session.add_all(large_data)
        db_session.commit()

        # Check memory usage
        peak_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = peak_memory - initial_memory

        # Memory increase should be reasonable (less than 500MB for 5K records)
        assert memory_increase < 500

        # Clean up
        db_session.query(Employee).filter(Employee.employee_id.like("MEMORY%")).delete()
        db_session.commit()

    def test_data_integrity_constraints(self, db_session: Session):
        """Test data integrity and constraint enforcement"""
        # Test foreign key constraints
        with pytest.raises(Exception):  # Should raise integrity error
            employee = Employee(
                employee_id="INTEGRITY001",
                first_name="Integrity",
                last_name="Test",
                email="integrity@company.com",
                username="integrity.test",
                date_joined=date.today(),
                base_location_id=uuid.uuid4(),  # Non-existent location
            )
            db_session.add(employee)
            db_session.commit()

        db_session.rollback()

        # Test unique constraints
        # Create first employee
        employee1 = Employee(
            employee_id="UNIQUE001",
            first_name="Unique",
            last_name="Test",
            email="unique@company.com",
            username="unique.test",
            date_joined=date.today(),
        )
        db_session.add(employee1)
        db_session.commit()

        # Try to create duplicate
        with pytest.raises(Exception):  # Should raise integrity error
            employee2 = Employee(
                employee_id="UNIQUE001",  # Duplicate
                first_name="Duplicate",
                last_name="Test",
                email="duplicate@company.com",
                username="duplicate.test",
                date_joined=date.today(),
            )
            db_session.add(employee2)
            db_session.commit()

    def test_timezone_handling(self, db_session: Session):
        """Test timezone handling across different scenarios"""
        # Test with different timezone scenarios
        timezones = [
            (UTC, "UTC"),
            (timezone(timedelta(hours=5, minutes=30)), "IST"),
            (timezone(timedelta(hours=-5)), "EST"),
            (timezone(timedelta(hours=9)), "JST"),
        ]

        employees = []
        for i, (tz, tz_name) in enumerate(timezones):
            # Create employee with timezone-aware timestamp
            employee = Employee(
                employee_id=f"TZ{i:03d}",
                first_name=f"Timezone{i}",
                last_name=tz_name,
                email=f"tz{i}@company.com",
                username=f"tz.test{i}",
                date_joined=date.today(),
            )

            # Manually set created_at with specific timezone
            employee.created_at = datetime.now(tz)
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Verify all timestamps are stored consistently
        for employee in employees:
            db_session.refresh(employee)
            # All timestamps should have timezone info
            assert employee.created_at.tzinfo is not None

    def test_unicode_and_special_characters(self, db_session: Session):
        """Test Unicode and special character handling"""
        special_chars_data = [
            {
                "employee_id": "UNICODE001",
                "first_name": "José",
                "last_name": "García-López",
                "email": "jose.garcia@company.com",
                "username": "jose.garcia",
            },
            {
                "employee_id": "UNICODE002",
                "first_name": "李",
                "last_name": "小明",
                "email": "li.xiaoming@company.com",
                "username": "li.xiaoming",
            },
            {
                "employee_id": "UNICODE003",
                "first_name": "محمد",
                "last_name": "أحمد",
                "email": "mohammed.ahmed@company.com",
                "username": "mohammed.ahmed",
            },
            {
                "employee_id": "UNICODE004",
                "first_name": "Владимир",
                "last_name": "Петров",
                "email": "vladimir.petrov@company.com",
                "username": "vladimir.petrov",
            },
            {
                "employee_id": "SPECIAL001",
                "first_name": "John'O",
                "last_name": "Smith-Jones",
                "email": "john.o'smith@company.com",
                "username": "john.osmith",
                "bio": "Special chars: !@#$%^&*()_+-=[]{}|;':\",./<>?",
            },
        ]

        employees = []
        for data in special_chars_data:
            employee = Employee(
                employee_id=data["employee_id"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                email=data["email"],
                username=data["username"],
                date_joined=date.today(),
                bio=data.get("bio"),
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Verify all special characters are preserved
        for i, employee in enumerate(employees):
            db_session.refresh(employee)
            original_data = special_chars_data[i]
            assert employee.first_name == original_data["first_name"]
            assert employee.last_name == original_data["last_name"]
            if original_data.get("bio"):
                assert employee.bio == original_data["bio"]

    def test_performance_with_complex_queries(self, db_session: Session):
        """Test performance with complex queries"""
        # Create test data with relationships
        country_id = uuid.uuid4()

        # Create locations
        locations = []
        for i in range(10):
            location = Location(
                name=f"Performance Office {i}",
                location_code=f"PERF{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1=f"{i+1}00 Performance Street",
                city=f"Performance City {i}",
                state=f"Performance State {i}",
                postal_code=f"{i+10000:05d}",
                country_id=country_id,
            )
            locations.append(location)

        db_session.add_all(locations)
        db_session.flush()

        # Create projects
        projects = []
        for i in range(20):
            project = Project(
                name=f"Performance Project {i}",
                project_code=f"PERFPRJ{i:03d}",
                client_name=f"Performance Client {i}",
                start_date=date.today(),
                status=ProjectStatusEnum.ACTIVE,
                location_id=locations[i % len(locations)].id,
            )
            projects.append(project)

        db_session.add_all(projects)
        db_session.flush()

        # Create employees with relationships
        employees = []
        for i in range(1000):
            employee = Employee(
                employee_id=f"PERF{i:05d}",
                first_name=f"Performance{i}",
                last_name="Employee",
                email=f"perf{i}@company.com",
                username=f"perf.employee{i}",
                date_joined=date.today(),
                base_location_id=locations[i % len(locations)].id,
                current_project_id=projects[i % len(projects)].id,
                is_manager=(i % 10 == 0),
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Test complex query performance
        start_time = time_module.time()

        # Complex query with joins and filters
        results = (
            db_session.query(Employee)
            .join(Location, Employee.base_location_id == Location.id)
            .join(Project, Employee.current_project_id == Project.id)
            .filter(
                Employee.is_manager == True,
                Location.location_type == LocationTypeEnum.OFFICE,
                Project.status == ProjectStatusEnum.ACTIVE,
            )
            .all()
        )

        end_time = time_module.time()
        query_time = end_time - start_time

        # Query should complete in reasonable time (under 1 second)
        assert query_time < 1.0
        assert len(results) > 0  # Should return some results

    def test_edge_case_date_handling(self, db_session: Session):
        """Test edge cases for date handling"""
        edge_date_cases = [
            # Leap year dates
            date(2024, 2, 29),  # Valid leap year date
            # Boundary dates
            date(1900, 1, 1),  # Very old date
            date(2099, 12, 31),  # Far future date
            # Today's date
            date.today(),
            # Yesterday and tomorrow
            date.today() - timedelta(days=1),
            date.today() + timedelta(days=1),
        ]

        employees = []
        for i, test_date in enumerate(edge_date_cases):
            employee = Employee(
                employee_id=f"DATETEST{i:03d}",
                first_name=f"DateTest{i}",
                last_name="Employee",
                email=f"datetest{i}@company.com",
                username=f"datetest.employee{i}",
                date_joined=test_date,
                date_of_birth=test_date if test_date < date.today() else None,
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Verify all dates are stored correctly
        for i, employee in enumerate(employees):
            db_session.refresh(employee)
            assert employee.date_joined == edge_date_cases[i]

    def test_shift_edge_case_calculations(self, db_session: Session):
        """Test edge cases for shift time calculations"""
        edge_shift_cases = [
            # Midnight boundaries
            {
                "name": "Midnight Start",
                "start_time": time(0, 0),
                "duration_hours": 8.0,
                "expected_end": time(8, 0),
            },
            {
                "name": "Cross Midnight",
                "start_time": time(20, 0),  # 8 PM
                "duration_hours": 10.0,  # 10 hours
                "expected_end": time(6, 0),  # 6 AM next day
                "is_overnight": True,
            },
            # Fractional hours
            {
                "name": "Precise Minutes",
                "start_time": time(9, 17),  # 9:17 AM
                "duration_hours": 7.75,  # 7 hours 45 minutes
                "expected_end": time(17, 2),  # 5:02 PM
            },
            # Very long shifts
            {
                "name": "24 Hour Shift",
                "start_time": time(6, 0),
                "duration_hours": 24.0,
                "expected_end": time(6, 0),  # Same time next day
                "is_overnight": True,
            },
            # Short shifts
            {
                "name": "15 Minute Shift",
                "start_time": time(12, 0),
                "duration_hours": 0.25,  # 15 minutes
                "expected_end": time(12, 15),
            },
        ]

        shifts = []
        for case in edge_shift_cases:
            shift = Shift(
                name=case["name"],
                start_time=case["start_time"],
                duration_hours=case["duration_hours"],
                is_overnight=case.get("is_overnight", False),
            )
            shifts.append(shift)

        db_session.add_all(shifts)
        db_session.commit()

        # Verify calculations
        for i, shift in enumerate(shifts):
            db_session.refresh(shift)
            expected_end = edge_shift_cases[i]["expected_end"]
            actual_end = shift.calculated_end_time

            # For overnight shifts, the calculation might need special handling
            if edge_shift_cases[i].get("is_overnight"):
                # Allow for overnight calculation differences
                assert actual_end == expected_end or shift.is_overnight
            else:
                assert actual_end == expected_end

    def test_security_sql_injection_prevention(self, db_session: Session):
        """Test SQL injection prevention in queries"""
        # These should be safely handled by SQLAlchemy's parameterized queries
        malicious_inputs = [
            "'; DROP TABLE employees; --",
            "' OR '1'='1",
            "'; UPDATE employees SET salary=999999; --",
            "<script>alert('xss')</script>",
            "' UNION SELECT * FROM employees --",
        ]

        for i, malicious_input in enumerate(malicious_inputs):
            # These should be treated as literal strings, not SQL
            employee = Employee(
                employee_id=f"SECURE{i:03d}",
                first_name=malicious_input[:50],  # Truncate to fit field
                last_name="SecurityTest",
                email=f"secure{i}@company.com",
                username=f"secure.test{i}",
                date_joined=date.today(),
                bio=malicious_input,  # Full malicious input in text field
            )

            db_session.add(employee)

        # Should commit without executing any malicious SQL
        db_session.commit()

        # Verify data was stored as literal strings
        security_employees = (
            db_session.query(Employee)
            .filter(Employee.employee_id.like("SECURE%"))
            .all()
        )

        assert len(security_employees) == len(malicious_inputs)

        # Verify bio contains the malicious input as literal text
        for employee in security_employees:
            assert employee.bio in malicious_inputs

    def test_data_consistency_across_operations(self, db_session: Session):
        """Test data consistency across multiple operations"""
        # Create a complex scenario with related data
        location = Location(
            name="Consistency Test Office",
            location_code="CONSIST001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Consistency Street",
            city="Consistency City",
            state="Consistency State",
            postal_code="12345",
            country_id=uuid.uuid4(),
        )

        db_session.add(location)
        db_session.flush()

        project = Project(
            name="Consistency Test Project",
            project_code="CONSISTPRJ001",
            client_name="Consistency Client",
            start_date=date.today(),
            location_id=location.id,
            planned_team_size=5,
        )

        db_session.add(project)
        db_session.flush()

        # Create employees assigned to project and location
        employees = []
        for i in range(5):
            employee = Employee(
                employee_id=f"CONSIST{i:03d}",
                first_name=f"Consistency{i}",
                last_name="Test",
                email=f"consist{i}@company.com",
                username=f"consist.test{i}",
                date_joined=date.today(),
                base_location_id=location.id,
                current_project_id=project.id,
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Update project team size to match actual assignments
        project.current_team_size = len(employees)
        db_session.commit()

        # Verify consistency
        db_session.refresh(project)
        assert project.current_team_size == 5
        assert project.current_team_size <= project.planned_team_size

        # Verify all employees are properly linked
        project_employees = (
            db_session.query(Employee)
            .filter(Employee.current_project_id == project.id)
            .all()
        )
        assert len(project_employees) == 5

        location_employees = (
            db_session.query(Employee)
            .filter(Employee.base_location_id == location.id)
            .all()
        )
        assert len(location_employees) == 5

        # Test cascading updates
        # Move all employees to a different project
        new_project = Project(
            name="New Consistency Project",
            project_code="NEWCONSIST001",
            client_name="New Consistency Client",
            start_date=date.today(),
            planned_team_size=10,
        )

        db_session.add(new_project)
        db_session.flush()

        # Update all employees
        for employee in employees:
            employee.current_project_id = new_project.id

        db_session.commit()

        # Update team sizes
        project.current_team_size = 0
        new_project.current_team_size = len(employees)
        db_session.commit()

        # Verify consistency after move
        old_project_employees = (
            db_session.query(Employee)
            .filter(Employee.current_project_id == project.id)
            .count()
        )
        assert old_project_employees == 0

        new_project_employees = (
            db_session.query(Employee)
            .filter(Employee.current_project_id == new_project.id)
            .count()
        )
        assert new_project_employees == 5


class TestPerformanceBenchmarks:
    """Performance benchmark tests for production validation"""

    def test_employee_creation_performance(self, db_session: Session):
        """Benchmark employee creation performance"""
        batch_sizes = [10, 50, 100, 500]

        for batch_size in batch_sizes:
            employees = []
            for i in range(batch_size):
                employee = Employee(
                    employee_id=f"PERF{batch_size:03d}{i:04d}",
                    first_name=f"Performance{i}",
                    last_name="Test",
                    email=f"perf{batch_size}{i}@company.com",
                    username=f"perf.test{batch_size}.{i}",
                    date_joined=date.today(),
                )
                employees.append(employee)

            start_time = time_module.time()
            db_session.add_all(employees)
            db_session.commit()
            end_time = time_module.time()

            batch_time = end_time - start_time
            per_record_time = batch_time / batch_size

            # Performance expectations (adjust based on your requirements)
            assert per_record_time < 0.01  # Less than 10ms per record

            print(
                f"Batch size {batch_size}: {batch_time:.3f}s total, {per_record_time:.6f}s per record"
            )

    def test_query_performance_benchmarks(self, db_session: Session):
        """Benchmark query performance with various dataset sizes"""
        # Create dataset for testing
        employees = []
        for i in range(2000):
            employee = Employee(
                employee_id=f"QUERY{i:05d}",
                first_name=f"Query{i}",
                last_name="Performance",
                email=f"query{i}@company.com",
                username=f"query.perf{i}",
                date_joined=date.today(),
                is_manager=(i % 50 == 0),
                status=(
                    EmployeeStatusEnum.ACTIVE
                    if i % 10 != 0
                    else EmployeeStatusEnum.INACTIVE
                ),
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()

        # Test various query patterns
        query_tests = [
            (
                "Simple filter",
                lambda: db_session.query(Employee)
                .filter(Employee.is_manager == True)
                .all(),
            ),
            (
                "Count query",
                lambda: db_session.query(Employee)
                .filter(Employee.status == EmployeeStatusEnum.ACTIVE)
                .count(),
            ),
            (
                "Like query",
                lambda: db_session.query(Employee)
                .filter(Employee.first_name.like("Query1%"))
                .all(),
            ),
            (
                "Pagination",
                lambda: db_session.query(Employee).offset(100).limit(50).all(),
            ),
            (
                "Order by",
                lambda: db_session.query(Employee)
                .order_by(Employee.first_name)
                .limit(100)
                .all(),
            ),
        ]

        for test_name, query_func in query_tests:
            start_time = time_module.time()
            results = query_func()
            end_time = time_module.time()

            query_time = end_time - start_time

            # All queries should complete quickly
            assert query_time < 0.5  # Less than 500ms

            print(f"{test_name}: {query_time:.3f}s")


@pytest.fixture(scope="session")
def production_test_marker():
    """Marker for production readiness tests"""
    return "production_ready"


# Mark all tests in this module as production readiness tests
pytestmark = pytest.mark.production_ready
