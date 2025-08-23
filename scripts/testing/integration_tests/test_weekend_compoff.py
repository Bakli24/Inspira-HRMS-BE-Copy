#!/usr/bin/env python3
"""
Test script to investigate why comp-off credit request was not triggered for weekend punch.
"""

import asyncio
from datetime import date, datetime

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models.compoff import CompoffCreditRequest
from src.models.employee import Employee
from src.models.punch import PunchRecord
from src.models.roster import RosterEntry
from src.services.compoff_service import auto_generate_compoff_credit_request, get_work_type


async def investigate_weekend_compoff():
    """Investigate why comp-off was not triggered for weekend punch"""

    async with AsyncSessionLocal() as session:
        try:
            # Find any active employee with recent punch records
            employees_result = await session.execute(
                select(Employee).where(Employee.is_active == True).limit(5)
            )
            employees = employees_result.scalars().all()

            if not employees:
                print("ERROR: No active employees found")
                return

            print("Available employees:")
            for emp in employees:
                print(f"  {emp.id} | {emp.employee_id} | {emp.first_name} {emp.last_name}")

            # Use the first employee for testing
            employee = employees[0]

            if not employee:
                print("ERROR: Employee not found")
                return

            print(
                f"SUCCESS: Found employee: {employee.first_name} {employee.last_name} ({employee.employee_id})"
            )

            # Get recent punch records for this employee (last 30 days)
            from datetime import timedelta

            thirty_days_ago = date.today() - timedelta(days=30)

            recent_punches = await session.execute(
                select(PunchRecord)
                .where(
                    and_(
                        PunchRecord.employee_id == employee.id, PunchRecord.date >= thirty_days_ago
                    )
                )
                .order_by(desc(PunchRecord.date))
                .limit(10)
            )
            punch_records = recent_punches.scalars().all()

            print(f"\nRecent punch records for {employee.employee_id}:")
            for punch in punch_records:
                print(
                    f"  {punch.date} | {punch.punch_in} - {punch.punch_out} | Hours: {punch.total_hours} | Status: {punch.punch_status}"
                )

                # Check if this is a weekend
                is_weekend = punch.date.weekday() >= 5
                print(f"    Weekend: {is_weekend} (weekday: {punch.date.weekday()})")

                # Check roster entry for this date
                roster_result = await session.execute(
                    select(RosterEntry).where(
                        and_(
                            RosterEntry.employee_id == employee.id,
                            RosterEntry.roster_date == punch.date,
                        )
                    )
                )
                roster_entry = roster_result.scalar_one_or_none()

                if roster_entry:
                    print(
                        f"    Roster: shift_code='{roster_entry.shift_code}', is_week_off={roster_entry.is_week_off}"
                    )
                    is_wo_shift = roster_entry.shift_code == "WO"
                    is_roster_week_off = roster_entry.is_week_off
                else:
                    print(f"    Roster: No roster entry found")
                    is_wo_shift = False
                    is_roster_week_off = False

                # Calculate work type
                work_type = get_work_type(is_weekend, is_roster_week_off, is_wo_shift)
                should_create_compoff = work_type != "REGULAR"

                print(
                    f"    Work type: {work_type} | Should create comp-off: {should_create_compoff}"
                )
                print(f"    Hours >= 4.0: {punch.total_hours and punch.total_hours >= 4.0}")

                # Check if comp-off request already exists
                existing_compoff = await session.execute(
                    select(CompoffCreditRequest).where(
                        and_(
                            CompoffCreditRequest.employee_id == employee.id,
                            CompoffCreditRequest.work_date == punch.date,
                        )
                    )
                )
                compoff_request = existing_compoff.scalar_one_or_none()

                if compoff_request:
                    print(
                        f"    SUCCESS: Comp-off request exists: {compoff_request.credit_amount} credits, status: {compoff_request.status}"
                    )
                else:
                    print(f"    ERROR: No comp-off request found")

                    # If this should have created a comp-off but didn't, try to create one now
                    if (
                        should_create_compoff
                        and punch.total_hours
                        and punch.total_hours >= 4.0
                        and punch.punch_status == "VALID"
                        and punch.punch_out is not None
                    ):

                        print(
                            f"    🔧 This punch should have triggered comp-off. Testing creation..."
                        )
                        try:
                            # Convert to datetime for the service
                            punch_in_dt = datetime.combine(punch.date, punch.punch_in.time())
                            punch_out_dt = datetime.combine(punch.date, punch.punch_out.time())

                            result = await auto_generate_compoff_credit_request(
                                session=session,
                                employee_id=employee.id,
                                punch_in=punch_in_dt,
                                punch_out=punch_out_dt,
                                work_type=work_type,
                                source_punch_id=punch.punch_id,
                            )

                            if result:
                                print(
                                    f"    SUCCESS: Successfully created comp-off request: {result.credit_amount} credits"
                                )
                            else:
                                print(
                                    f"    WARNING: Comp-off creation returned None (possibly duplicate)"
                                )

                        except Exception as e:
                            print(f"    ERROR: Error creating comp-off: {e}")
                            import traceback

                            traceback.print_exc()

                print()  # Empty line between records

        except Exception as e:
            print(f"ERROR: {e}")
            import traceback

            traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(investigate_weekend_compoff())
