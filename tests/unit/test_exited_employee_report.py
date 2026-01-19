import pytest
from datetime import date, timedelta
from uuid import uuid4
from sqlalchemy import select
from src.models.employee import Employee
from src.services.attendance_report_service import AttendanceReportService

@pytest.mark.asyncio
async def test_exited_employee_inclusion(db_session):
    """
    Test that the attendance report includes:
    1. Active employees
    2. Inactive employees who left during the period
    And excludes:
    3. Inactive employees who left before the period
    """
    service = AttendanceReportService(db_session)
    
    # Define a test period: Jan 2026 (Dec 21, 2025 to Jan 20, 2026)
    month = 1
    year = 2026
    start_date = date(2025, 12, 21)
    end_date = date(2026, 1, 20)
    
    # 1. Active employee - should be included
    emp_active = Employee(
        id=uuid4(),
        employee_id="ACTIVE001",
        first_name="Active",
        last_name="User",
        email="active@test.com",
        username="active.user",
        date_joined=date(2025, 1, 1),
        is_active=True
    )
    
    # 2. Inactive employee who left during the period (e.g., Jan 5, 2026) - should be included
    emp_left_during = Employee(
        id=uuid4(),
        employee_id="LEFT_DURING",
        first_name="Left",
        last_name="During",
        email="left_during@test.com",
        username="left.during",
        date_joined=date(2025, 1, 1),
        date_of_exit=date(2026, 1, 5),
        is_active=False
    )
    
    # 3. Inactive employee who left before the period (e.g., Nov 30, 2025) - should be excluded
    emp_left_before = Employee(
        id=uuid4(),
        employee_id="LEFT_BEFORE",
        first_name="Left",
        last_name="Before",
        email="left_before@test.com",
        username="left.before",
        date_joined=date(2025, 1, 1),
        date_of_exit=date(2025, 11, 30),
        is_active=False
    )

    # 4. Inactive employee with no exit date but date_joined before end_date - should be included (safety net)
    emp_no_exit_date = Employee(
        id=uuid4(),
        employee_id="NO_EXIT_DATE",
        first_name="No",
        last_name="ExitDate",
        email="no_exit@test.com",
        username="no.exit",
        date_joined=date(2025, 1, 1),
        is_active=False
    )
    
    db_session.add_all([emp_active, emp_left_during, emp_left_before, emp_no_exit_date])
    await db_session.commit()
    
    # Fetch the report
    report = await service.get_attendance_report(month=month, year=year, limit=100)
    
    employee_ids = [emp["empCode"] for emp in report["employees"]]
    
    assert "ACTIVE001" in employee_ids
    assert "LEFT_DURING" in employee_ids
    assert "NO_EXIT_DATE" in employee_ids
    assert "LEFT_BEFORE" not in employee_ids
    
    print("✅ Test passed: Correct employees included in the report.")

@pytest.mark.asyncio
async def test_get_departments_list_includes_inactive(db_session):
    """Test that get_departments_list includes departments of inactive employees."""
    from src.models.departments import Department
    
    service = AttendanceReportService(db_session)
    
    # Create a department
    dept = Department(id=uuid4(), name="Exited Dept", is_active=True)
    db_session.add(dept)
    await db_session.flush()
    
    # Create an inactive employee in that department
    emp = Employee(
        id=uuid4(),
        employee_id="DEPT001",
        first_name="Dept",
        last_name="Test",
        email="dept@test.com",
        username="dept.test",
        date_joined=date(2025, 1, 1),
        is_active=False,
        department_id=dept.id
    )
    db_session.add(emp)
    await db_session.commit()
    
    depts = await service.get_departments_list()
    assert "Exited Dept" in depts
    print("✅ Test passed: Inactive employee departments included.")
