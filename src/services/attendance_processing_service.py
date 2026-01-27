"""
Attendance Processing Service - Converts punch records into attendance summaries

This service processes PunchRecord entries and creates corresponding AttendanceRecord summaries
for daily attendance tracking and reporting.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.location import Location
from src.models.leave import Holiday, HolidayType
from src.models.punch import AttendanceRecord, PunchRecord
from src.models.regularization import RegularizationReason, RegularizationStatus
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class AttendanceProcessingService(BaseService[AttendanceRecord]):
    """Service to process punch records into attendance summaries"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, AttendanceRecord)

    async def process_daily_attendance(
        self, employee_id: UUID, attendance_date: date
    ) -> Optional[AttendanceRecord]:
        """
        Process all punch records for an employee on a specific date into attendance record

        Args:
            employee_id: Employee UUID
            attendance_date: Date to process attendance for
            session: Database session

        Returns:
            Created or updated AttendanceRecord, or None if no punches found
        """
        # Add validation
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        validate.validate_required_field(attendance_date, "Attendance date")

        # Get all punch records for this employee and date
        query = (
            select(PunchRecord)
            .options(selectinload(PunchRecord.regularization_request))
            .where(
                and_(PunchRecord.employee_id == employee_id, PunchRecord.date == attendance_date)
            )
            .order_by(PunchRecord.created_at)
        )

        # Add validation
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        result = await self.db.execute(query)
        punch_records = result.scalars().all()

        if not punch_records:
            return None
        # Check if it's a holiday for this employee
        emp_state_query = (
            select(Location.state)
            .select_from(Employee)
            .join(Location, Employee.work_location_id == Location.id)
            .where(Employee.id == employee_id)
        )
        emp_state_result = await self.db.execute(emp_state_query)
        employee_state = emp_state_result.scalar_one_or_none()

        holiday_query = select(Holiday).where(
            and_(
                Holiday.holiday_date == attendance_date,
                Holiday.is_active == True
            )
        )
        holiday_result = await self.db.execute(holiday_query)
        day_holidays = holiday_result.scalars().all()

        is_holiday = False
        for h in day_holidays:
            # Skip Optional holidays as requested
            if h.type == HolidayType.OPTIONAL:
                continue
            is_national = not h.state or len(h.state) == 0 or "All States" in h.state
            is_state_match = employee_state and h.state and employee_state in h.state
            if is_national or is_state_match:
                is_holiday = True
                break

        # Calculate attendance data from punch records
        first_punch_in = None
        last_punch_out = None
        total_hours = Decimal("0.00")

        for punch in punch_records:
            if punch.punch_in and (not first_punch_in or punch.punch_in < first_punch_in):
                first_punch_in = punch.punch_in

            if punch.punch_out and (not last_punch_out or punch.punch_out > last_punch_out):
                last_punch_out = punch.punch_out

            if punch.total_hours:
                total_hours += punch.total_hours

        # Determine attendance status
        attendance_status = self._determine_attendance_status(punch_records, total_hours)

        # Check if attendance record already exists
        existing_query = select(AttendanceRecord).where(
            and_(
                AttendanceRecord.employee_id == employee_id,
                AttendanceRecord.attendance_date == attendance_date,
            )
        )

        existing_result = await self.db.execute(existing_query)
        existing_record = existing_result.scalar_one_or_none()

        if existing_record:
            # Update existing record
            existing_record.first_punch_in = first_punch_in
            existing_record.last_punch_out = last_punch_out
            existing_record.total_hours_worked = total_hours
            existing_record.attendance_status = attendance_status
            existing_record.is_holiday = is_holiday
            existing_record.updated_at = datetime.now(timezone.utc)

            return existing_record
        else:
            # Create new attendance record
            attendance_record = AttendanceRecord(
                employee_id=employee_id,
                attendance_date=attendance_date,
                first_punch_in=first_punch_in,
                last_punch_out=last_punch_out,
                total_hours_worked=total_hours,
                attendance_status=attendance_status,
                is_holiday=is_holiday,
            )

            self.db.add(attendance_record)
            return attendance_record

    def _determine_attendance_status(
        self, punch_records: List[PunchRecord], total_hours: Decimal
    ) -> str:
        """
        Determine attendance status based on punch records and hours worked

        Args:
            punch_records: List of punch records for the day
            total_hours: Total hours worked

        Returns:
            Attendance status: PRESENT, ABSENT, LATE, EARLY_OUT, HALF_DAY
        """

        if not punch_records:
            return "ABSENT"

        # PRIORITY 0: CLIENT_HOLIDAY regularization - Always PRESENT regardless of hours
        # Check if any punch record for this day is marked as a holiday and regularized
        # OR check if it's linked to an approved CLIENT_HOLIDAY regularization
        for punch in punch_records:
            # Reverting to broader check: holiday OR identical in/out times (00:00 to 00:00)
            is_holiday_override = punch.is_holiday or (punch.punch_in and punch.punch_in == punch.punch_out)
            
            if is_holiday_override and punch.punch_status == "REGULARIZED":
                return "PRESENT"

            if hasattr(punch, 'regularization_request') and punch.regularization_request:
                reg_request = punch.regularization_request
                # Check if it's an approved CLIENT_HOLIDAY regularization
                if (reg_request.reason_code == RegularizationReason.CLIENT_HOLIDAY and
                    reg_request.status == RegularizationStatus.APPROVED):
                    return "PRESENT"

        # Check if employee punched in at all
        has_punch_in = any(record.punch_in for record in punch_records)
        if not has_punch_in:
            return "ABSENT"

        # Check for incomplete punch (punch in without punch out)
        incomplete_punches = [
            record for record in punch_records if record.punch_in and not record.punch_out
        ]
        if incomplete_punches:
            # Employee is still working or forgot to punch out
            return "PRESENT"

        # Determine based on hours worked
        if total_hours >= Decimal("8.0"):
            # Check if late or early out
            # LOGIC IMPROVEMENT: Prioritize REGULARIZED punches or ignore flags if any record is REGULARIZED
            has_regularized = any(record.punch_status == "REGULARIZED" for record in punch_records)
            
            for record in punch_records:
                # If the day has a REGULARIZED punch, we ignore 'is_late'/'is_early_out' from other 'VALID' (natural) punches
                # because they are likely incorrect (hence why regularization was needed)
                if has_regularized and record.punch_status != "REGULARIZED":
                    continue
                    
                if record.is_late:
                    return "LATE"
                if record.is_early_out:
                    return "EARLY_OUT"
            return "PRESENT"
        elif total_hours >= Decimal("4.0"):
            return "HALF_DAY"
        else:
            return "ABSENT"

    async def process_employee_date_range(
        self, employee_id: UUID, start_date: date, end_date: date
    ) -> List[AttendanceRecord]:
        """
        Process attendance for an employee across a date range

        Args:
            employee_id: Employee UUID
            start_date: Start date (inclusive)
            end_date: End date (inclusive)
            session: Database session

        Returns:
            List of processed attendance records
        """

        processed_records = []
        current_date = start_date

        while current_date <= end_date:
            # Add validation
            employee_id = validate.validate_uuid(employee_id, "Employee ID")
            start_date, end_date = validate.validate_date_range(start_date, end_date)

            attendance_record = await self.process_daily_attendance(employee_id, current_date)

            if attendance_record:
                processed_records.append(attendance_record)

            # Move to next date
            from datetime import timedelta

            current_date = current_date + timedelta(days=1)

        return processed_records

    async def _process_all_employees_for_date_internal(
        self, target_date: date
    ) -> List[AttendanceRecord]:
        """
        Process attendance for all employees who have punch records on a specific date

        Args:
            target_date: Date to process
            session: Database session

        Returns:
            List of processed attendance records
        """

        # Get all employees who have punch records on this date
        query = select(PunchRecord.employee_id).where(PunchRecord.date == target_date).distinct()

        result = await self.db.execute(query)
        employee_ids = result.scalars().all()

        processed_records = []
        for employee_id in employee_ids:
            attendance_record = await self.process_daily_attendance(employee_id, target_date)

            if attendance_record:
                processed_records.append(attendance_record)

        await self.db.commit()

        return processed_records

    @staticmethod
    async def process_all_employees_for_date(
        target_date: date, session: AsyncSession
    ) -> List[AttendanceRecord]:
        """
        Static method to process attendance for all employees on a specific date

        Args:
            target_date: Date to process
            session: Database session

        Returns:
            List of processed attendance records
        """
        service = AttendanceProcessingService(session)
        return await service._process_all_employees_for_date_internal(target_date)
