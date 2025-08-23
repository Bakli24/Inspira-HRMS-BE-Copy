#!/usr/bin/env python3
"""Debug script to check attendance and punch data for IEIPL2708"""

import asyncio
import os
import sys
from datetime import date, datetime

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.punch import AttendanceRecord, PunchRecord


async def debug_attendance_data():
    """Debug attendance data for IEIPL2708"""

    async for session in get_async_session():
        try:
            # Find the employee
            employee_result = await session.execute(
                select(Employee).where(Employee.employee_id == "IEIPL2708")
            )
            employee = employee_result.scalar_one_or_none()

            if not employee:
                print("Employee IEIPL2708 not found!")
                return

            print(f"Found employee: {employee.first_name} {employee.last_name} (ID: {employee.id})")

            # Check the date range from the API call (month=7, year=2025)
            # Payroll period: 21st of month to 20th of next month
            # Month 7 = August, so: Aug 21, 2025 to Sep 20, 2025
            start_date = date(2025, 8, 21)
            end_date = date(2025, 9, 20)

            # Also check for month=6 which would include our data (July 21 to Aug 20)
            start_date_prev = date(2025, 7, 21)
            end_date_prev = date(2025, 8, 20)

            print(f"Checking date range: {start_date} to {end_date}")
            print(f"Also checking previous period: {start_date_prev} to {end_date_prev}")

            # Check attendance records for current period
            attendance_result = await session.execute(
                select(AttendanceRecord).where(
                    and_(
                        AttendanceRecord.employee_id == employee.id,
                        AttendanceRecord.attendance_date >= start_date,
                        AttendanceRecord.attendance_date <= end_date,
                    )
                )
            )
            attendance_records = attendance_result.scalars().all()

            print(f"\nFound {len(attendance_records)} attendance records for current period:")
            for record in attendance_records:
                print(
                    f"  - {record.attendance_date}: {record.attendance_status} ({record.total_hours_worked}h)"
                )

            # Check attendance records for previous period (which should include our data)
            attendance_result_prev = await session.execute(
                select(AttendanceRecord).where(
                    and_(
                        AttendanceRecord.employee_id == employee.id,
                        AttendanceRecord.attendance_date >= start_date_prev,
                        AttendanceRecord.attendance_date <= end_date_prev,
                    )
                )
            )
            attendance_records_prev = attendance_result_prev.scalars().all()

            print(f"\nFound {len(attendance_records_prev)} attendance records for previous period:")
            for record in attendance_records_prev:
                print(
                    f"  - {record.attendance_date}: {record.attendance_status} ({record.total_hours_worked}h)"
                )

            # Check punch records for the same period
            punch_result = await session.execute(
                select(PunchRecord)
                .where(
                    and_(
                        PunchRecord.employee_id == employee.id,
                        PunchRecord.date >= start_date,
                        PunchRecord.date <= end_date,
                    )
                )
                .order_by(PunchRecord.date)
            )
            punch_records = punch_result.scalars().all()

            print(f"\nFound {len(punch_records)} punch records:")
            for record in punch_records:
                print(
                    f"  - {record.date}: IN={record.punch_in}, OUT={record.punch_out}, Hours={record.total_hours}"
                )

            # Check any attendance records at all for this employee
            all_attendance_result = await session.execute(
                select(AttendanceRecord)
                .where(AttendanceRecord.employee_id == employee.id)
                .order_by(AttendanceRecord.attendance_date.desc())
                .limit(10)
            )
            all_attendance = all_attendance_result.scalars().all()

            print(f"\nLast 10 attendance records for this employee:")
            for record in all_attendance:
                print(
                    f"  - {record.attendance_date}: {record.attendance_status} ({record.total_hours_worked}h)"
                )

            # Check any punch records at all for this employee
            all_punch_result = await session.execute(
                select(PunchRecord)
                .where(PunchRecord.employee_id == employee.id)
                .order_by(PunchRecord.date.desc())
                .limit(10)
            )
            all_punch = all_punch_result.scalars().all()

            print(f"\nLast 10 punch records for this employee:")
            for record in all_punch:
                print(
                    f"  - {record.date}: IN={record.punch_in}, OUT={record.punch_out}, Hours={record.total_hours}"
                )

        except Exception as e:
            print(f"Error: {e}")
            import traceback

            traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(debug_attendance_data())
