import asyncio
from datetime import date

import requests
from sqlalchemy import and_, select

from src.db.database import get_async_session
from src.models.compoff import CompoffAvailRequest
from src.models.employee import Employee
from src.models.punch import PunchRecord
from src.models.roster import RosterEntry


async def debug_attendance():
    """Debug attendance data for IEIPL2708"""

    async for session in get_async_session():
        try:
            # Find employee
            emp_result = await session.execute(
                select(Employee).where(Employee.employee_id == "IEIPL2708")
            )
            employee = emp_result.scalar_one_or_none()

            if not employee:
                print("Employee IEIPL2708 not found")
                return

            print(f"Found employee: {employee.first_name} {employee.last_name} (ID: {employee.id})")

            # Check what period the API is processing for month=7, year=2025
            print(f"\n--- API Period Calculation for month=7, year=2025 ---")
            month = 7
            year = 2025

            # This is the same logic from the service
            if month == 0:  # January (0-indexed)
                start_date = date(year - 1, 12, 21)
                end_date = date(year, 1, 20)
            else:
                start_date = date(year, month, 21)
                end_date = date(year, month + 1, 20)

            print(f"Period: {start_date} to {end_date}")
            print(
                f"This covers: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}"
            )

            # Check punch records for July 12th and 17th, 2025
            dates_to_check = [
                date(2025, 8, 12),  # 12th August (shows P)
                date(2025, 8, 17),  # 17th August (should be 0.5P on WO)
                date(2025, 8, 20),  # 20th August (should be CO)
            ]

            # Also check all punch records for this employee in 2025
            print(f"\n--- All punch records for 2025 ---")
            all_punch_result = await session.execute(
                select(PunchRecord)
                .where(
                    and_(
                        PunchRecord.employee_id == employee.id,
                        PunchRecord.date >= date(2025, 1, 1),
                        PunchRecord.date <= date(2025, 12, 31),
                    )
                )
                .order_by(PunchRecord.date)
            )
            all_punches = all_punch_result.scalars().all()

            if all_punches:
                for punch in all_punches:
                    print(
                        f"Date: {punch.date}, Punch: {punch.punch_in} to {punch.punch_out}, Hours: {punch.total_hours}"
                    )
            else:
                print("No punch records found for 2025")

            # Check the punch_records table structure
            print(f"\n--- Sample punch records (any employee) ---")
            sample_punch_result = await session.execute(select(PunchRecord).limit(3))
            sample_punches = sample_punch_result.scalars().all()

            for punch in sample_punches:
                print(
                    f"Employee: {punch.employee_id}, Date: {punch.date}, Punch: {punch.punch_in} to {punch.punch_out}"
                )

            # Check recent punch records
            print(f"\n--- Recent punch records ---")
            recent_punch_result = await session.execute(
                select(PunchRecord).order_by(PunchRecord.date.desc()).limit(5)
            )
            recent_punches = recent_punch_result.scalars().all()

            for punch in recent_punches:
                print(
                    f"Employee: {punch.employee_id}, Date: {punch.date}, Hours: {punch.total_hours}"
                )

            for check_date in dates_to_check:
                print(f"\n--- Checking {check_date} ---")

                # Check punch records
                punch_result = await session.execute(
                    select(PunchRecord).where(
                        and_(PunchRecord.employee_id == employee.id, PunchRecord.date == check_date)
                    )
                )
                punches = punch_result.scalars().all()

                if punches:
                    for punch in punches:
                        print(
                            f"Punch: {punch.punch_in} to {punch.punch_out}, Hours: {punch.total_hours}"
                        )
                else:
                    print("No punch records found")

                # Check roster entries
                roster_result = await session.execute(
                    select(RosterEntry).where(
                        and_(
                            RosterEntry.employee_id == employee.id,
                            RosterEntry.roster_date == check_date,
                        )
                    )
                )
                roster_entries = roster_result.scalars().all()

                if roster_entries:
                    for roster in roster_entries:
                        print(
                            f"Roster: shift_code={roster.shift_code}, is_week_off={roster.is_week_off}"
                        )
                else:
                    print("No roster entries found")

                # Check comp off requests for August 20th
                if check_date == date(2025, 8, 20):
                    comp_off_result = await session.execute(
                        select(CompoffAvailRequest).where(
                            and_(
                                CompoffAvailRequest.employee_id == employee.id,
                                CompoffAvailRequest.start_date <= check_date,
                                CompoffAvailRequest.end_date >= check_date,
                            )
                        )
                    )
                    comp_off_requests = comp_off_result.scalars().all()

                    if comp_off_requests:
                        for co_req in comp_off_requests:
                            print(
                                f"Comp Off Request: {co_req.start_date} to {co_req.end_date}, Status: {co_req.status}"
                            )
                    else:
                        print("No comp off requests found")

                # Check what weekday this is
                weekday = check_date.weekday()
                weekdays = [
                    "Monday",
                    "Tuesday",
                    "Wednesday",
                    "Thursday",
                    "Friday",
                    "Saturday",
                    "Sunday",
                ]
                print(f"Weekday: {weekdays[weekday]} ({weekday})")

        except Exception as e:
            print(f"Error: {e}")
            import traceback

            traceback.print_exc()
        finally:
            await session.close()
            break


if __name__ == "__main__":
    asyncio.run(debug_attendance())
