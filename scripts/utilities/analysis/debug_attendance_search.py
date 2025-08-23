#!/usr/bin/env python3
"""
Debug script to check attendance data for employee IEIPL3221
"""

import os
import sys

from sqlalchemy import and_, create_engine, or_
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.models.attendance_report import PayrollPeriod
from src.models.employee import Employee
from src.models.punch import AttendanceRecord

# Add the project root to Python path
sys.path.insert(0, os.path.abspath("."))


def debug_employee_attendance():
    """Debug function to check employee and attendance data"""

    settings = get_settings()

    # Create engine and session
    engine = create_engine(settings.database_url)
    SessionLocal = sessionmaker(bind=engine)

    with SessionLocal() as session:
        print("=== Employee Search Debug ===")

        # Search for employee with IEIPL3221
        search_term = "IEIPL3221"
        print(f"Searching for employee with term: {search_term}")

        # Try exact match on employee_id
        employee = session.query(Employee).filter(Employee.employee_id == search_term).first()

        if employee:
            print(
                f"✓ Found employee (exact match): {employee.employee_id} - {employee.first_name} {employee.last_name}"
            )
        else:
            print(f"✗ No exact match found for employee_id: {search_term}")

            # Try LIKE search
            employee = (
                session.query(Employee)
                .filter(Employee.employee_id.ilike(f"%{search_term}%"))
                .first()
            )

            if employee:
                print(
                    f"✓ Found employee (LIKE match): {employee.employee_id} - {employee.first_name} {employee.last_name}"
                )
            else:
                print(f"✗ No LIKE match found for: {search_term}")

                # Try broader search
                employees = (
                    session.query(Employee)
                    .filter(
                        or_(
                            Employee.first_name.ilike(f"%{search_term}%"),
                            Employee.last_name.ilike(f"%{search_term}%"),
                            Employee.employee_id.ilike(f"%{search_term}%"),
                            Employee.email.ilike(f"%{search_term}%"),
                        )
                    )
                    .all()
                )

                print(f"Found {len(employees)} employees with broader search:")
                for emp in employees:
                    print(f"  - {emp.employee_id}: {emp.first_name} {emp.last_name} ({emp.email})")

        if employee:
            print(f"\\n=== Employee Details ===")
            print(f"ID: {employee.id}")
            print(f"Employee ID: {employee.employee_id}")
            print(f"Employee Number: {employee.employee_number}")
            print(f"Name: {employee.first_name} {employee.last_name}")
            print(f"Email: {employee.email}")
            print(f"Is Active: {employee.is_active}")

            print(f"\\n=== Attendance Records Check ===")

            # Get payroll period for July 2025
            start_date, end_date = PayrollPeriod.get_payroll_period(
                6, 2025
            )  # July is month 6 (0-based)
            print(f"Checking attendance for period: {start_date} to {end_date}")

            # Check attendance records
            attendance_records = (
                session.query(AttendanceRecord)
                .filter(
                    and_(
                        AttendanceRecord.employee_id == employee.id,
                        AttendanceRecord.attendance_date >= start_date,
                        AttendanceRecord.attendance_date <= end_date,
                    )
                )
                .all()
            )

            print(f"Found {len(attendance_records)} attendance records for this period")

            if attendance_records:
                print("\\nAttendance Records:")
                for record in attendance_records[:10]:  # Show first 10
                    print(f"  - {record.attendance_date}: {record.attendance_status}")

                if len(attendance_records) > 10:
                    print(f"  ... and {len(attendance_records) - 10} more records")
            else:
                print("\\nNo attendance records found!")

                # Check if there are ANY attendance records for this employee
                any_attendance = (
                    session.query(AttendanceRecord)
                    .filter(AttendanceRecord.employee_id == employee.id)
                    .count()
                )

                print(f"Total attendance records for this employee (all time): {any_attendance}")

                # Show some sample dates if any exist
                if any_attendance > 0:
                    sample_records = (
                        session.query(AttendanceRecord)
                        .filter(AttendanceRecord.employee_id == employee.id)
                        .limit(5)
                        .all()
                    )

                    print("Sample attendance records:")
                    for record in sample_records:
                        print(f"  - {record.attendance_date}: {record.attendance_status}")

        # Also check total employees and attendance records in system
        print(f"\\n=== System Statistics ===")
        total_employees = session.query(Employee).count()
        total_active_employees = session.query(Employee).filter(Employee.is_active == True).count()
        total_attendance_records = session.query(AttendanceRecord).count()

        print(f"Total employees in system: {total_employees}")
        print(f"Total active employees: {total_active_employees}")
        print(f"Total attendance records: {total_attendance_records}")


if __name__ == "__main__":
    debug_employee_attendance()
