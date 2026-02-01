"""
Regularization service implementing comprehensive attendance regularization workflow.

This service handles:
- Eligibility validation (60-day lookback window for all eligible working days)
- Quota management (7 regularizations per payroll cycle, after grace period)
- Grace period: Until Oct 20, 2025 - No quota enforcement, extended eligibility
- Approval workflow integration
- Notification system integration
- Audit logging
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

import pytz
from sqlalchemy import and_, delete, desc, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.config import get_settings
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.employee import Employee
from src.models.punch import PunchRecord
from src.models.regularization import (
    RegularizationQuota,
    RegularizationReason,
    RegularizationRequest,
    RegularizationStatus,
)
from src.models.roster import RosterEntry
from src.models.shift import Shift
from src.services.base_service import BaseService
from src.services.compoff_service import (
    auto_generate_compoff_credit_request,
    create_async_notification,
    mark_approval_notifications_actioned,
)
from src.services.attendance_processing_service import AttendanceProcessingService
from src.utils.validators import CommonValidators as validate


class RegularizationError(Exception):
    """Custom exception for regularization-specific errors"""

    def __init__(self, code: str, message: str, details: dict = None):
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


class RegularizationService(BaseService[RegularizationRequest]):

    def __init__(self, db: AsyncSession):
        super().__init__(db, RegularizationRequest)

    @staticmethod
    def get_current_app_date(client_timezone: str = None) -> date:
        """Get current date in the specified timezone or fallback to server timezone"""
        if client_timezone:
            try:
                client_tz = pytz.timezone(client_timezone)
                current_date = datetime.now(client_tz).date()
                return current_date
            except Exception:
                # If invalid timezone, fall back to server timezone
                pass

        # Fallback to server timezone
        settings = get_settings()
        app_tz = pytz.timezone(settings.app_timezone)
        return datetime.now(app_tz).date()

    @staticmethod
    def get_payroll_cycle(date_val: date) -> tuple[int, int]:
        """
        Calculate payroll cycle (year, month) for a given date.
        Payroll cycle runs from 21st of previous month to 20th of current month.
        Example: July 21 -> Aug 20 is Aug payroll cycle
        """
        if date_val.day >= 21:
            # Date is from 21st onwards, so it belongs to next month's cycle
            if date_val.month == 12:
                return date_val.year + 1, 1
            else:
                return date_val.year, date_val.month + 1
        else:
            # Date is before 21st, so it belongs to current month's cycle
            return date_val.year, date_val.month

    @staticmethod
    def get_payroll_cycle_dates(year: int, month: int) -> tuple[date, date]:
        """Get start and end dates for a payroll cycle"""
        if month == 1:
            start_date = date(year - 1, 12, 21)
        else:
            start_date = date(year, month - 1, 21)

        if month == 12:
            end_date = date(year + 1, 1, 20)
        else:
            end_date = date(year, month, 20)

        return start_date, end_date

    @staticmethod
    def is_grace_period_active(check_date: date = None) -> bool:
        """
        Check if regularization grace period is active (no quota enforcement).
        Grace period: Until October 20, 2025
        After this date, normal quota system (7 per cycle) applies.
        """
        if check_date is None:
            check_date = RegularizationService.get_current_app_date()

        # Grace period end date: October 20, 2025
        GRACE_PERIOD_END = date(2025, 10, 20)

        return check_date <= GRACE_PERIOD_END

    async def get_working_days_in_range(
        self, employee_id: UUID, start_date: date, end_date: date
    ) -> list[date]:
        """
        Get list of eligible days for regularization (ALL shifts EXCEPT PH and approved leaves) for an employee in a date range.
        ALL shifts are eligible for regularization EXCEPT:
        - PH (Public Holiday) shifts
        - Days with approved leaves
        Uses RosterEntry table for actual shift assignments.
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        start_date, end_date = validate.validate_date_range(start_date, end_date)

        # Get employee's roster entries for the date range
        result = await self.db.execute(
            select(RosterEntry)
            .options(selectinload(RosterEntry.shift))
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date >= start_date,
                    RosterEntry.roster_date <= end_date,
                )
            )
            .order_by(RosterEntry.roster_date)
        )

        roster_entries = result.scalars().all()

        # Get approved leaves for the date range
        from src.models.leave import LeaveApplication

        leave_result = await self.db.execute(
            select(LeaveApplication).where(
                and_(
                    LeaveApplication.employee_id == employee_id,
                    LeaveApplication.status == "APPROVED",
                    LeaveApplication.start_date <= end_date,
                    LeaveApplication.end_date >= start_date,
                )
            )
        )

        approved_leaves = leave_result.scalars().all()

        # Create a set of dates with approved leaves for efficient lookup
        leave_dates = set()
        for leave in approved_leaves:
            # Add all dates in the leave range
            current_date = leave.start_date
            while current_date <= leave.end_date:
                if start_date <= current_date <= end_date:
                    leave_dates.add(current_date)
                current_date += timedelta(days=1)

        # Generate all dates in the range
        eligible_days = []
        current_date_iter = start_date
        while current_date_iter <= end_date:
            # Skip if this date has an approved leave
            if current_date_iter not in leave_dates:
                eligible_days.append(current_date_iter)
            current_date_iter += timedelta(days=1)

        return eligible_days

    async def get_incomplete_punches(
        self, employee_id: UUID, target_date: date
    ) -> PunchRecord | None:
        """
        Check if there's an incomplete punch record for the given date.
        Returns the incomplete punch record if found, None otherwise.
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        result = await self.db.execute(
            select(PunchRecord)
            .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == target_date))
            .order_by(PunchRecord.created_at.desc())
        )

        punch_record = result.scalars().first()

        if punch_record is None:
            # No punch record exists - this is incomplete
            return None

        # Check if punch record is incomplete
        if punch_record.punch_in is None or punch_record.punch_out is None:
            return punch_record

        # Punch record is complete
        return None

    async def get_eligible_dates_for_regularization(
        self, employee_id: UUID, current_date: date = None, client_timezone: str = None
    ) -> list[dict]:
        """
        Get list of eligible dates for regularization.

        GRACE PERIOD: Until Oct 20, 2025 - All dates up to Oct 20, 2025 are eligible (60-day lookback)
        AFTER Oct 20: All dates within last 60 days with mapped shifts are eligible

        Returns list of dictionaries with date, missing fields, and reason.
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        if current_date is None:
            current_date = RegularizationService.get_current_app_date(client_timezone)

        # Get current payroll cycle boundaries
        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(current_date)
        cycle_start, cycle_end = RegularizationService.get_payroll_cycle_dates(cycle_year, cycle_month)

        # Check if grace period is active
        grace_period_active = RegularizationService.is_grace_period_active(current_date)
        GRACE_PERIOD_END = date(2025, 10, 20)

        if grace_period_active:
            # During grace period: Show all dates up to Oct 20, 2025
            # Start from current payroll cycle start or a reasonable lookback
            lookback_start = current_date - timedelta(days=60)  # Look back 60 days for extended coverage
            # COMMENTED OUT: Payroll cycle restriction - Allow full 60-day lookback
            # start_date = max(lookback_start, cycle_start)
            start_date = lookback_start
            end_date = min(current_date - timedelta(days=1), GRACE_PERIOD_END)  # Don't go beyond grace period end
        else:
            # After grace period: 60-day lookback window
            lookback_start = current_date - timedelta(
                days=60
            )  # Look back 60 days to get all eligible working days
            end_date = current_date - timedelta(days=1)  # Exclude today
            # COMMENTED OUT: Payroll cycle restriction - Allow full 60-day lookback
            # start_date = max(lookback_start, cycle_start)
            start_date = lookback_start

        # Get eligible days (ALL shifts EXCEPT PH and approved leaves) in the constrained range
        eligible_days = await self.get_working_days_in_range(employee_id, start_date, end_date)

        # Show ALL eligible days from the lookback period (no 15-day limit)
        if grace_period_active:
            eligible_working_days = eligible_days  # No limit during grace period
        else:
            eligible_working_days = eligible_days  # Show all days within 60-day lookback

        eligible_dates = []

        for work_date in eligible_working_days:

            # Check if there's already a pending or approved regularization for this date
            existing_request = await self.db.execute(
                select(RegularizationRequest).where(
                    and_(
                        RegularizationRequest.employee_id == employee_id,
                        RegularizationRequest.regularization_date == work_date,
                        RegularizationRequest.status.in_([
                            RegularizationStatus.PENDING,
                            RegularizationStatus.APPROVED
                        ]),
                    )
                )
            )

            existing_req = existing_request.scalars().first()
            # Do NOT skip if request exists. We want the frontend to see this date as "rostered"
            # to avoid the misleading "roster not updated" warning.
            # We will mark it as already having a request.

            # Check for incomplete punches
            result = await self.db.execute(
                select(PunchRecord).where(
                    and_(PunchRecord.employee_id == employee_id, PunchRecord.date == work_date)
                ).order_by(desc(PunchRecord.created_at))
            )

            punch_record = result.scalars().first()

            missing_fields = []
            is_low_hours = False
            total_working_hours = 0

            if punch_record is None:
                missing_fields = ["punch_in", "punch_out"]
            else:
                if punch_record.punch_in is None:
                    missing_fields.append("punch_in")
                if punch_record.punch_out is None:
                    missing_fields.append("punch_out")

                # Check if both punch times exist but total hours < 8
                if punch_record.punch_in and punch_record.punch_out:
                    time_diff = punch_record.punch_out - punch_record.punch_in
                    total_working_hours = time_diff.total_seconds() / 3600
                    if total_working_hours < 8:
                        is_low_hours = True
                        missing_fields.append("insufficient_hours")

            # Get shift information for this date
            shift_info = await self.db.execute(
                select(RosterEntry)
                .options(selectinload(RosterEntry.shift))
                .where(
                    and_(
                        RosterEntry.employee_id == employee_id,
                        RosterEntry.roster_date == work_date,
                        RosterEntry.effective_from <= work_date,
                        or_(
                            RosterEntry.effective_to.is_(None),
                            RosterEntry.effective_to >= work_date,
                        ),
                    )
                )
                .order_by(
                    RosterEntry.is_manual_override.desc(),
                    RosterEntry.created_at.desc()
                )
            )

            roster_entry = shift_info.scalars().first()
            shift_details = None

            if roster_entry:
                if roster_entry.shift:
                    shift = roster_entry.shift
                    # Calculate end time for overnight shifts
                    if shift.is_overnight:
                        shift_end_datetime = datetime.combine(
                            work_date, shift.start_time
                        ) + timedelta(hours=shift.duration_hours)
                        shift_end_time = shift_end_datetime.time()
                        is_end_next_day = shift_end_datetime.date() > work_date
                    else:
                        shift_start_datetime = datetime.combine(work_date, shift.start_time)
                        shift_end_datetime = shift_start_datetime + timedelta(
                            hours=shift.duration_hours
                        )
                        shift_end_time = shift_end_datetime.time()
                        is_end_next_day = False

                    shift_details = {
                        "shift_name": shift.name,
                        "shift_code": roster_entry.shift_code,
                        "shift_type": shift.shift_type,
                        "start_time": (
                            shift.start_time.strftime("%H:%M") if shift.start_time else None
                        ),
                        "end_time": shift_end_time.strftime("%H:%M") if shift_end_time else None,
                        "duration_hours": shift.duration_hours,
                        "is_overnight": shift.is_overnight,
                        "is_end_next_day": is_end_next_day,
                    }
                else:
                    # Roster entry exists but no shift object (e.g. WO)
                    shift_details = {
                        "shift_name": roster_entry.shift_code or "No Shift",
                        "shift_code": roster_entry.shift_code or "NA",
                        "shift_type": "OFF" if roster_entry.is_week_off else "REGULAR",
                        "start_time": None,
                        "end_time": None,
                        "duration_hours": 0,
                        "is_overnight": False,
                        "is_end_next_day": False,
                    }
            else:
                # No roster entry for this date (unassigned day)
                # We still include it as an eligible date for regularization
                shift_details = {
                    "shift_name": "No Schedule",
                    "shift_code": "NA",
                    "shift_type": "REGULAR",
                    "start_time": None,
                    "end_time": None,
                    "duration_hours": 0,
                    "is_overnight": False,
                    "is_end_next_day": False,
                }

            # Determine if regularization is actually needed
            needs_reg = len(missing_fields) > 0 or is_low_hours

            # We include ALL rostered dates to prevent the "Roster not updated" warning in frontend
            eligible_dates.append(
                {
                    "date": work_date,
                    "missing_fields": missing_fields,
                    "existing_punch_in": punch_record.punch_in.time() if punch_record and punch_record.punch_in else None,
                    "existing_punch_out": punch_record.punch_out.time() if punch_record and punch_record.punch_out else None,
                    "total_working_hours": total_working_hours if punch_record and punch_record.punch_in and punch_record.punch_out else None,
                    "is_low_hours": is_low_hours,
                    "shift_info": shift_details,
                    "needs_regularization": needs_reg,
                    "is_roster_updated": True,
                    "has_existing_request": bool(existing_req)
                }
            )

        return eligible_dates

    async def get_or_create_quota(
        self, employee_id: UUID, target_date: date = None
    ) -> RegularizationQuota:
        """Get or create regularization quota for employee's current payroll cycle"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        if target_date is None:
            target_date = RegularizationService.get_current_app_date()

        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(target_date)

        # Try to get existing quota
        result = await self.db.execute(
            select(RegularizationQuota).where(
                and_(
                    RegularizationQuota.employee_id == employee_id,
                    RegularizationQuota.payroll_cycle_year == cycle_year,
                    RegularizationQuota.payroll_cycle_month == cycle_month,
                )
            )
        )

        # Use first() to handle potential legacy duplicates gracefully
        quota = result.scalars().first()

        if quota is None:
            # Create new quota for this cycle
            quota = RegularizationQuota(
                employee_id=employee_id,
                payroll_cycle_year=cycle_year,
                payroll_cycle_month=cycle_month,
                regularizations_used=0,
                regularizations_limit=7,
            )
            self.db.add(quota)
            await self.db.commit()
            await self.db.refresh(quota)

        return quota

    async def get_actual_quota_usage(self, employee_id: UUID, target_date: date = None) -> int:
        """
        Calculate actual quota usage by counting approved regularization requests
        excluding CLIENT_HOLIDAY requests for the current payroll cycle.
        """
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        if target_date is None:
            target_date = RegularizationService.get_current_app_date()

        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(target_date)

        # Count approved requests excluding CLIENT_HOLIDAY
        result = await self.db.execute(
            select(RegularizationRequest).where(
                and_(
                    RegularizationRequest.employee_id == employee_id,
                    RegularizationRequest.payroll_cycle_year == cycle_year,
                    RegularizationRequest.payroll_cycle_month == cycle_month,
                    RegularizationRequest.status == RegularizationStatus.APPROVED,
                    RegularizationRequest.reason_code != RegularizationReason.CLIENT_HOLIDAY,
                )
            )
        )

        approved_requests = result.scalars().all()
        return len(approved_requests)

    async def get_pending_regularizations_count(self, employee_id: UUID, target_date: date = None) -> int:
        """
        Count pending regularization requests for the current payroll cycle.
        """
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        if target_date is None:
            target_date = RegularizationService.get_current_app_date()

        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(target_date)

        # Count pending requests for current cycle
        result = await self.db.execute(
            select(RegularizationRequest).where(
                and_(
                    RegularizationRequest.employee_id == employee_id,
                    RegularizationRequest.payroll_cycle_year == cycle_year,
                    RegularizationRequest.payroll_cycle_month == cycle_month,
                    RegularizationRequest.status == RegularizationStatus.PENDING,
                )
            )
        )

        pending_requests = result.scalars().all()
        return len(pending_requests)

    async def validate_regularization_request(
        self,
        employee_id: UUID,
        regularization_date: date,
        proposed_punch_in: time | None = None,
        proposed_punch_out: time | None = None,
        client_timezone: str = None,
        reason_code: RegularizationReason = None,
    ) -> None:
        """
        Comprehensive validation for regularization request.
        Raises RegularizationError if validation fails.
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        current_date = RegularizationService.get_current_app_date(client_timezone)

        # 1. Check if date is not today or future
        if regularization_date >= current_date:
            raise RegularizationError(
                "ERR_INVALID_DATE",
                "Cannot regularize attendance for today or future dates",
                {"date": regularization_date.isoformat()},
            )

        # 2. Check if date is within the allowed window (60 days, excluding leaves)
        eligible_dates = await self.get_eligible_dates_for_regularization(
            employee_id, current_date, client_timezone
        )

        target_date_info = next(
            (ed for ed in eligible_dates if ed["date"] == regularization_date), None
        )
        if not target_date_info:
            raise RegularizationError(
                "ERR_NOT_ELIGIBLE_DATE",
                f"Date {regularization_date} is not eligible for regularization. Attendance cannot be regularized for dates with approved leaves or dates beyond the 60-day lookback period.",
                {"date": regularization_date.isoformat()},
            )

        # 4. Check for duplicate active regularization requests
        existing_request = await self.db.execute(
            select(RegularizationRequest).where(
                and_(
                    RegularizationRequest.employee_id == employee_id,
                    RegularizationRequest.regularization_date == regularization_date,
                    RegularizationRequest.status.in_([RegularizationStatus.PENDING, RegularizationStatus.APPROVED]),
                )
            )
        )

        # Use first() to handle legacy duplicates gracefully - if duplicates exist, we just need to know one exists
        existing = existing_request.scalars().first()
        if existing:
            status_msg = "pending" if existing.status == RegularizationStatus.PENDING else "approved"
            raise RegularizationError(
                "ERR_DUPLICATE_REQUEST",
                f"A {status_msg} regularization request already exists for {regularization_date}. You cannot submit another request for the same date.",
                {"date": regularization_date.isoformat(), "existing_status": existing.status.value},
            )

        # 5. Check payroll cycle quota
        # Exemptions: CLIENT_HOLIDAY (always) OR during grace period (until Oct 20, 2025)
        is_grace_period = RegularizationService.is_grace_period_active(regularization_date)

        if reason_code != RegularizationReason.CLIENT_HOLIDAY and not is_grace_period:
            quota = await self.get_or_create_quota(employee_id, regularization_date)
            if quota.is_quota_exhausted:
                cycle_start, cycle_end = RegularizationService.get_payroll_cycle_dates(
                    quota.payroll_cycle_year, quota.payroll_cycle_month
                )
                raise RegularizationError(
                    "ERR_QUOTA_EXCEEDED",
                    f"Regularization quota exceeded for current payroll cycle. Used: {quota.regularizations_used}/{quota.regularizations_limit}",
                    {
                        "used": quota.regularizations_used,
                        "limit": quota.regularizations_limit,
                        "cycle_start": cycle_start.isoformat(),
                        "cycle_end": cycle_end.isoformat(),
                    },
                )
        else:
            if reason_code == RegularizationReason.CLIENT_HOLIDAY:
                pass # Skipping quota check for CLIENT_HOLIDAY request
            else:
                pass # Skipping quota check - Grace period active until Oct 20, 2025

        # 6. Validate proposed times if provided
        if proposed_punch_in and proposed_punch_out:
            # Check if punch out is after punch in
            punch_in_datetime = datetime.combine(regularization_date, proposed_punch_in)
            punch_out_datetime = datetime.combine(regularization_date, proposed_punch_out)

            # Handle case where punch out is next day (night shift)
            if proposed_punch_out < proposed_punch_in:
                punch_out_datetime = datetime.combine(
                    regularization_date + timedelta(days=1), proposed_punch_out
                )

            total_hours = (punch_out_datetime - punch_in_datetime).total_seconds() / 3600

            # CLIENT_HOLIDAY exemption: Allow 0 hours (00:00-00:00) for holidays
            if reason_code == RegularizationReason.CLIENT_HOLIDAY:
                # For CLIENT_HOLIDAY, we allow 0 hours (00:00-00:00) since it's a non-working holiday
                # Still validate maximum hours for safety (though unlikely for holiday)
                if total_hours > 24:
                    raise RegularizationError(
                        "ERR_INVALID_SHIFT_DURATION",
                        f"Shift duration cannot exceed 24 hours. Proposed duration: {total_hours:.2f} hours",
                        {"proposed_hours": total_hours, "max_hours": 24},
                    )
            else:
                # Business rule for regular working days: maximum 16 hours shift
                if total_hours > 16:
                    raise RegularizationError(
                        "ERR_INVALID_SHIFT_DURATION",
                        f"Shift duration cannot exceed 16 hours. Proposed duration: {total_hours:.2f} hours",
                        {"proposed_hours": total_hours, "max_hours": 16},
                    )

                # Business rule for regular working days: minimum 8 hours shift
                if total_hours < 8:
                    raise RegularizationError(
                        "ERR_INVALID_SHIFT_DURATION",
                        f"Shift duration cannot be less than 8 hours. Proposed duration: {total_hours:.2f} hours",
                        {"proposed_hours": total_hours, "min_hours": 8},
                    )

    async def submit_regularization_request(
        self,
        employee_id: UUID,
        regularization_date: date,
        reason_code: RegularizationReason,
        employee_comment: str | None = None,
        proposed_punch_in: time | None = None,
        proposed_punch_out: time | None = None,
        client_timezone: str = None,
    ) -> RegularizationRequest:
        # Store client_timezone for use in notifications
        self.client_timezone = client_timezone
        """
        Submit a new regularization request.
        Validates request, creates approval workflow, and sends notifications.
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        if employee_comment:
            validate.validate_string_length(
                employee_comment, max_length=500, field_name="Employee Comment"
            )

        # Get employee details with manager info preloaded
        from sqlalchemy.orm import selectinload

        employee_result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.manager_l1))  # Preload manager relationship if exists
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise RegularizationError("ERR_EMPLOYEE_NOT_FOUND", f"Employee {employee_id} not found")

        # Validate the request
        await self.validate_regularization_request(
            employee_id, regularization_date, proposed_punch_in, proposed_punch_out, client_timezone, reason_code
        )

        # Get manager for approval
        if not employee.manager_l1_id:
            raise RegularizationError(
                "ERR_NO_MANAGER",
                f"No manager (manager_l1_id) found for employee {employee.employee_id}. Cannot route approval request.",
            )

        # Get payroll cycle
        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(regularization_date)

        # Create approval request first
        approval_request = ApprovalRequest(
            workflow_id=1,  # Assuming workflow ID 1 for regularization
            requester_id=employee_id,
            entity_type="regularization",
            entity_id=0,  # Will be updated after creating regularization request
            status=ApprovalStatus.PENDING,
            request_data='{"type": "regularization"}',
        )
        self.db.add(approval_request)
        await self.db.flush()  # Get the ID

        # Create regularization request
        regularization_request = RegularizationRequest(
            employee_id=employee_id,
            approver_id=employee.manager_l1_id,
            regularization_date=regularization_date,
            reason_code=reason_code,
            employee_comment=employee_comment,
            proposed_punch_in=proposed_punch_in,
            proposed_punch_out=proposed_punch_out,
            status=RegularizationStatus.PENDING,
            approval_request_id=approval_request.id,
            payroll_cycle_year=cycle_year,
            payroll_cycle_month=cycle_month,
        )
        self.db.add(regularization_request)
        await self.db.flush()

        # Update approval request with regularization entity_id
        # Convert UUID to integer hash since entity_id expects integer
        approval_request.entity_id = regularization_request.id.int % 2147483647

        # Send notifications but don't commit yet - let the caller handle commit
        await self._send_submission_notifications(regularization_request)
        await self.db.flush()  # Ensure ID is generated but don't commit

        # Before returning, refresh the request with preloaded relationships
        refreshed_result = await self.db.execute(
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.employee),
                selectinload(RegularizationRequest.approver),
            )
            .where(RegularizationRequest.id == regularization_request.id)
        )
        final_request = refreshed_result.scalar_one()
        return final_request

    async def _execute_revocation(self, request: RegularizationRequest, decision_reason: str | None = None) -> None:
        """Helper to execute revocation (rollback) details"""
        from src.models.compoff import CompOffBalance, CompoffCreditRequest
        from src.models.punch import PunchRecord
        from sqlalchemy import select, update, delete, text
        
        # 1. Handle Comp-Off management
        if request.punch_record_id:
            balance_result = await self.db.execute(
                select(CompOffBalance).where(CompOffBalance.source_punch_id == request.punch_record_id)
            )
            balance = balance_result.scalar_one_or_none()
            if balance:
                # Deactivate the balance record
                balance.is_active = False
                balance.updated_at = datetime.utcnow()

            # Also cancel any PENDING credit requests
            await self.db.execute(
                update(CompoffCreditRequest)
                .where(CompoffCreditRequest.source_punch_id == request.punch_record_id)
                .values(status="CANCELLED", updated_at=datetime.utcnow())
            )

        # 2. Restore Quota
        is_grace_period = RegularizationService.is_grace_period_active(request.regularization_date)
        if request.reason_code != RegularizationReason.CLIENT_HOLIDAY and not is_grace_period:
            quota = await self.get_or_create_quota(request.employee_id, request.regularization_date)
            if quota.regularizations_used > 0:
                quota.regularizations_used -= 1
                quota.updated_at = datetime.utcnow()

        # 3. Handle Punch Record removal
        punch_id_to_delete = request.punch_record_id
        if punch_id_to_delete:
            # Nullify references first
            await self.db.execute(
                update(RegularizationRequest)
                .where(RegularizationRequest.punch_record_id == punch_id_to_delete)
                .values(punch_record_id=None)
            )
            
            # Legacy cleanup
            try:
                await self.db.execute(
                    text("UPDATE attendance_regularization_requests SET punch_record_id = NULL WHERE punch_record_id = :pid"),
                    {"pid": punch_id_to_delete}
                )
            except Exception:
                pass

            await self.db.flush()
            
            # Delete the punch record
            await self.db.execute(
                delete(PunchRecord).where(PunchRecord.punch_id == punch_id_to_delete)
            )

        # 4. Final status updates
        request.status = RegularizationStatus.REVOKED
        if decision_reason:
            request.decision_reason = decision_reason
        request.processed_at = datetime.utcnow()

    async def approve_regularization_request(
        self,
        request_id: UUID,
        approver_id: UUID,
        decision_reason: str,
        approved_punch_in: time | None = None,
        approved_punch_out: time | None = None,
        client_timezone: str = "Asia/Kolkata",
    ) -> RegularizationRequest:
        """
        Approve a regularization request.
        Creates/updates punch record and increments quota usage.
        """
        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        approver_id = validate.validate_uuid(approver_id, "Approver ID")
        validate.validate_required_field(decision_reason, "Decision Reason")
        from sqlalchemy.orm import selectinload
        from sqlalchemy import select, and_, update, delete, text
        from src.models.compoff import CompOffBalance, CompoffCreditRequest

        # Get the request
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.employee))
            .where(RegularizationRequest.id == request_id)
        )

        request = result.scalar_one_or_none()
        if not request:
            raise RegularizationError(
                "ERR_REQUEST_NOT_FOUND", f"Regularization request {request_id} not found"
            )

        # If this is a revocation approval, handle the rollback logic
        if request.status == RegularizationStatus.REVOKE_PENDING:
            await self._execute_revocation(request, decision_reason)

            # Find the specific ApprovalRequest for this revocation
            # Note: We used entity_type="regularization_revocation"
            rev_approval_result = await self.db.execute(
                select(ApprovalRequest).where(
                    and_(
                        ApprovalRequest.entity_id == request.id.int % 2147483647,
                        ApprovalRequest.entity_type == "regularization_revocation",
                        ApprovalRequest.status == ApprovalStatus.PENDING
                    )
                )
            )
            rev_approval_request = rev_approval_result.scalar_one_or_none()
            if rev_approval_request:
                rev_approval_request.status = ApprovalStatus.APPROVED
                rev_approval_request.completed_at = datetime.utcnow()
                await mark_approval_notifications_actioned(self.db, rev_approval_request.id)

            # Send notifications (in-app and email)
            await self._send_revocation_approval_notifications(
                request=request,
                decision_reason=decision_reason
            )

            await self.db.commit()
            
            # 5. Recalculate Attendance
            try:
                processing_service = AttendanceProcessingService(self.db)
                await processing_service.process_daily_attendance(
                    employee_id=request.employee_id,
                    attendance_date=request.regularization_date
                )
                await self.db.commit()
            except Exception:
                pass
                
            await self.db.refresh(request)
            return request

        # --- Standard Approval Logic for PENDING requests ---
        if request.status != RegularizationStatus.PENDING:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

        # Prevent self-approval for HR-raised requests
        if request.approval_request_id:
            approval_result = await self.db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
            )
            approval_req = approval_result.scalar_one_or_none()
            if approval_req and approval_req.requester_id == approver_id:
                raise RegularizationError(
                    "ERR_SELF_APPROVAL",
                    "You cannot approve your own request. Please ask another manager or HR to approve.",
                )

        if request.approver_id != approver_id:
            # Check for delegation
            from src.services.delegation_service import DelegationService
            from src.core.enums import ModuleEnum
            
            delegation_service = DelegationService(self.db)
            is_delegated = await delegation_service.check_delegation(
                delegator_id=request.approver_id,
                delegate_id=approver_id,
                module=ModuleEnum.REGULARIZATION
            )
            
            if not is_delegated:
                raise RegularizationError(
                    "ERR_UNAUTHORIZED_APPROVER",
                    f"User {approver_id} is not authorized to approve this request",
                )

        # Use approved times or fallback to proposed times
        final_punch_in = approved_punch_in or request.proposed_punch_in
        final_punch_out = approved_punch_out or request.proposed_punch_out

        # Create or update punch record with timezone context
        punch_record = await self._create_or_update_punch_record(
            request.employee_id, request.regularization_date, final_punch_in, final_punch_out,
            client_timezone=client_timezone, reason_code=request.reason_code
        )

        # Update regularization request
        request.status = RegularizationStatus.APPROVED
        request.decision_reason = decision_reason
        request.approved_punch_in = final_punch_in
        request.approved_punch_out = final_punch_out
        request.processed_at = datetime.utcnow()
        request.punch_record_id = punch_record.punch_id

        # Update approval request
        if request.approval_request_id:
            approval_result = await self.db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
            )
            approval_request = approval_result.scalar_one_or_none()
            if approval_request:
                approval_request.status = ApprovalStatus.APPROVED
                approval_request.completed_at = datetime.utcnow()
                # Sync notifications: mark any action-required notifications as actioned
                await mark_approval_notifications_actioned(self.db, approval_request.id)

        # Increment quota usage
        # Exemptions: CLIENT_HOLIDAY (always) OR during grace period (until Oct 20, 2025)
        is_grace_period = RegularizationService.is_grace_period_active(request.regularization_date)

        if request.reason_code != RegularizationReason.CLIENT_HOLIDAY and not is_grace_period:
            quota = await self.get_or_create_quota(request.employee_id, request.regularization_date)
            quota.regularizations_used += 1
            quota.updated_at = datetime.utcnow()
        else:
            if request.reason_code == RegularizationReason.CLIENT_HOLIDAY:
                pass # Skipping quota increment for CLIENT_HOLIDAY
            else:
                pass # Skipping quota increment - Grace period active

        # Try to generate comp-off credit request if applicable (WO/PH shifts)
        await self._try_generate_compoff_for_regularization(
            request.employee_id, request.regularization_date, punch_record, request
        )

        # Send notifications before commit
        await self._send_approval_notifications(request)

        await self.db.commit()
        # Trigger attendance processing to update summary records
        try:
            processing_service = AttendanceProcessingService(self.db)
            await processing_service.process_daily_attendance(
                employee_id=request.employee_id,
                attendance_date=request.regularization_date
            )
            await self.db.commit()
        except Exception:
            # Don't fail the whole operation if summary update fails
            pass
        await self.db.refresh(request)

        return request

    async def reject_regularization_request(
        self, request_id: UUID, approver_id: UUID, decision_reason: str | None = None
    ) -> RegularizationRequest:
        """Reject a regularization request with optional reason"""
        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        approver_id = validate.validate_uuid(approver_id, "Approver ID")
        # Validation for decision_reason is removed as it's now optional
        # Get the request
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.employee))
            .where(RegularizationRequest.id == request_id)
        )

        request = result.scalar_one_or_none()

        if not request:
            raise RegularizationError(
                "ERR_REQUEST_NOT_FOUND", f"Regularization request {request_id} not found"
            )

        # If this is a revocation rejection, revert status to APPROVED
        if request.status == RegularizationStatus.REVOKE_PENDING:
            request.status = RegularizationStatus.APPROVED
            request.decision_reason = f"Revocation Rejected: {decision_reason}"
            request.processed_at = datetime.utcnow()

            from sqlalchemy import and_
            # Find the specific ApprovalRequest for this revocation
            rev_approval_result = await self.db.execute(
                select(ApprovalRequest).where(
                    and_(
                        ApprovalRequest.entity_id == request.id.int % 2147483647,
                        ApprovalRequest.entity_type == "regularization_revocation",
                        ApprovalRequest.status == ApprovalStatus.PENDING
                    )
                )
            )
            rev_approval_request = rev_approval_result.scalar_one_or_none()
            if rev_approval_request:
                rev_approval_request.status = ApprovalStatus.REJECTED
                rev_approval_request.completed_at = datetime.utcnow()
                await mark_approval_notifications_actioned(self.db, rev_approval_request.id)

            # Notify employee that revocation was rejected (in-app and email)
            await self._send_revocation_rejection_notifications(
                request=request,
                decision_reason=decision_reason
            )

            await self.db.commit()
            await self.db.refresh(request)
            return request

        # --- Standard Rejection Logic for PENDING requests ---
        if request.status != RegularizationStatus.PENDING:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

        # Prevent self-approval for HR-raised requests
        if request.approval_request_id:
            approval_result = await self.db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
            )
            approval_req = approval_result.scalar_one_or_none()
            if approval_req and approval_req.requester_id == approver_id:
                raise RegularizationError(
                    "ERR_SELF_APPROVAL",
                    "You cannot reject your own request. Please ask another manager or HR to take action.",
                )

        if request.approver_id != approver_id:
            # Check for delegation
            from src.services.delegation_service import DelegationService
            from src.core.enums import ModuleEnum
            
            delegation_service = DelegationService(self.db)
            is_delegated = await delegation_service.check_delegation(
                delegator_id=request.approver_id,
                delegate_id=approver_id,
                module=ModuleEnum.REGULARIZATION
            )
            
            if not is_delegated:
                raise RegularizationError(
                    "ERR_UNAUTHORIZED_APPROVER",
                    f"User {approver_id} is not authorized to reject this request",
                )

        # Update regularization request
        request.status = RegularizationStatus.REJECTED
        request.decision_reason = decision_reason
        request.processed_at = datetime.utcnow()

        if request.approval_request_id:
            approval_result = await self.db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
            )
            approval_request = approval_result.scalar_one_or_none()
            if approval_request:
                approval_request.status = ApprovalStatus.REJECTED
                approval_request.completed_at = datetime.utcnow()
                # Sync notifications: mark any action-required notifications as actioned
                await mark_approval_notifications_actioned(self.db, approval_request.id)



        # Send notifications before commit
        await self._send_rejection_notifications(request)

        await self.db.commit()
        await self.db.refresh(request)

        return request

    async def revoke_regularization_request(
        self, request_id: UUID, employee_id: UUID, is_hr: bool = False
    ) -> RegularizationRequest:
        """
        Revoke a regularization request.
        Handles both PENDING (cancel) and APPROVED (rollback) states.
        """
        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        # 1. Fetch the request
        query = select(RegularizationRequest).options(selectinload(RegularizationRequest.employee)).where(RegularizationRequest.id == request_id)
        
        # If not HR, enforce ownership
        if not is_hr:
             query = query.where(RegularizationRequest.employee_id == employee_id)
             
        result = await self.db.execute(query)
        request = result.scalar_one_or_none()
        
        if not request:
            raise RegularizationError("ERR_REQUEST_NOT_FOUND", "Regularization request not found or not owned by you")

        if request.status == RegularizationStatus.REVOKED:
            return request # Already revoked

        if request.status == RegularizationStatus.REJECTED:
             raise RegularizationError("ERR_CANNOT_REVOKE_REJECTED", "Cannot revoke a rejected request")

        # 2. Logic for PENDING requests (Cancel immediately)
        if request.status == RegularizationStatus.PENDING:
            if request.approval_request_id:
                approval_result = await self.db.execute(
                    select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
                )
                approval_request = approval_result.scalar_one_or_none()
                if approval_request:
                    approval_request.status = ApprovalStatus.CANCELLED
                    approval_request.completed_at = datetime.utcnow()
            
            request.status = RegularizationStatus.REVOKED
            request.updated_at = datetime.utcnow()
            await self.db.commit()
            return request

        # 3. Logic for APPROVED requests (Requires Manager Approval)
        if request.status == RegularizationStatus.APPROVED:
            # A. Check for utilized Comp-Off (Safety check before even requesting)
            from src.models.compoff import CompOffBalance
            
            if request.punch_record_id:
                balance_result = await self.db.execute(
                    select(CompOffBalance).where(CompOffBalance.source_punch_id == request.punch_record_id)
                )
                balance = balance_result.scalar_one_or_none()
                if balance and balance.credits_used > 0:
                    raise RegularizationError(
                        "ERR_COMPOFF_UTILIZED", 
                        f"Cannot request revocation: {balance.credits_used} comp-off credits already utilized."
                    )
            
            # HR Direct Revocation
            if is_hr:
                await self._execute_revocation(request, decision_reason="Revoked by HR Admin")
                
                # Send notifications
                # We need to construct a mock ApprovalRequest-like object or notify employee directly
                # However, reusing _send_revocation_approval_notifications might fail if it tries to fetch an approval request
                # Looking at _send_revocation_approval_notifications logic:
                # It fetches manager. It doesn't strictly need ApprovalRequest object unless it uses it for links.
                # Let's inspect _send_revocation_approval_notifications separately or implement custom notification here.
                
                # For safety, let's implement a direct notification here
                await create_async_notification(
                    session=self.db,
                    recipient_id=request.employee_id,
                    title="Regularization Revoked by HR",
                    message=f"Your regularization request for {request.regularization_date.strftime('%Y-%m-%d')} has been revoked by HR Admin.",
                    notification_type="INFO",
                    category="ATTENDANCE_REGULARIZATION"
                )
                # We could also email using email_service directly if imports available.
                
                await self.db.commit()
                return request

            # B. Create a new Approval Request for the revocation

            # B. Create a new Approval Request for the revocation
            # Note: We don't delete/rollback anything yet. We wait for manager approval.
            
            # Fetch employee again for manager info
            employee_result = await self.db.execute(
                select(Employee).where(Employee.id == employee_id)
            )
            employee = employee_result.scalar_one()

            if not employee.manager_l1_id:
                raise RegularizationError(
                    "ERR_NO_MANAGER",
                    "No manager found to approve your revocation request."
                )

            # Create approval request
            revocation_approval = ApprovalRequest(
                workflow_id=1,  # Using same regularization workflow
                requester_id=employee_id,
                entity_type="regularization_revocation", # Distinct type
                entity_id=request.id.int % 2147483647,
                status=ApprovalStatus.PENDING,
                request_data='{"type": "regularization_revocation"}',
            )
            self.db.add(revocation_approval)
            await self.db.flush()

            # Update regularization request
            request.status = RegularizationStatus.REVOKE_PENDING
            # We don't overwrite approval_request_id because that tracks the original approval.
            # However, for the inbox to work, we might need to link it.
            # The inbox usually looks for ApprovalRequest objects.
            
            request.updated_at = datetime.utcnow()
            
            # Send notification to manager about revocation request
            # We'll need a new notification helper or adapt existing one
            await self._send_revocation_request_notifications(request, revocation_approval)

            await self.db.commit()
            await self.db.refresh(request)
            return request

        if request.status == RegularizationStatus.REVOKE_PENDING:
            raise RegularizationError("ERR_REVOCATION_PENDING", "A revocation request is already pending approval for this regularization.")

        return request


    async def _create_or_update_punch_record(
        self,
        employee_id: UUID,
        work_date: date,
        punch_in: time | None,
        punch_out: time | None,
        client_timezone: str = "Asia/Kolkata",
        reason_code: str | RegularizationReason | None = None,
    ) -> PunchRecord:
        """Create or update punch record with regularized times and clean up duplicates"""
        import pytz
        from sqlalchemy import delete

        # Get timezone object for conversion
        try:
            tz = pytz.timezone(client_timezone)
        except Exception:
            # Fallback to IST if invalid timezone
            tz = pytz.timezone("Asia/Kolkata")

        # Fetch ALL existing punch records for the employee and date
        # This is critical to avoid multiple punches for the same shift date
        result = await self.db.execute(
            select(PunchRecord)
            .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == work_date))
            .order_by(PunchRecord.created_at.desc())
        )
        punch_records = result.scalars().all()

        # We will use the latest record if it exists, and delete all others
        punch_record = None
        if punch_records:
            punch_record = punch_records[0]
            # If there are multiple records, delete the others to prevent status conflicts
            if len(punch_records) > 1:
                other_ids = [p.punch_id for p in punch_records[1:]]
                await self.db.execute(
                    delete(PunchRecord).where(PunchRecord.punch_id.in_(other_ids))
                )
                print(f"🧹 REGULARIZATION: Cleaned up {len(other_ids)} extra punch records for {work_date}")

        if punch_record:
            # Update existing record
            if punch_in:
                # Convert Local to UTC
                punch_in_local = tz.localize(datetime.combine(work_date, punch_in))
                punch_record.punch_in = punch_in_local.astimezone(pytz.UTC)

            if punch_out:
                # Handle next day punch out for night shifts
                punch_out_date = work_date
                if punch_in and punch_out < punch_in:
                    punch_out_date = work_date + timedelta(days=1)

                # Convert Local to UTC
                punch_out_local = tz.localize(datetime.combine(punch_out_date, punch_out))
                punch_record.punch_out = punch_out_local.astimezone(pytz.UTC)

            # Mark as regularized
            punch_record.punch_status = "REGULARIZED"
            
            # Determine if this is a Client Holiday based on reason_code
            reason_val = str(reason_code.value if hasattr(reason_code, 'value') else reason_code)
            is_client_holiday = (reason_val == str(RegularizationReason.CLIENT_HOLIDAY.value))

            # Set holiday flag for Client Holiday reasoning
            if reason_code and is_client_holiday:
                punch_record.is_holiday = True
            
            punch_record.validation_notes = (
                f"Regularized on {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC (Client TZ: {client_timezone})"
            )
            punch_record.updated_at = datetime.utcnow()
        else:
            # Create new record
            punch_in_datetime = None
            punch_out_datetime = None

            if punch_in:
                # Convert Local to UTC
                punch_in_local = tz.localize(datetime.combine(work_date, punch_in))
                punch_in_datetime = punch_in_local.astimezone(pytz.UTC)

            if punch_out:
                punch_out_date = work_date
                if punch_in and punch_out < punch_in:
                    punch_out_date = work_date + timedelta(days=1)

                # Convert Local to UTC
                punch_out_local = tz.localize(datetime.combine(punch_out_date, punch_out))
                punch_out_datetime = punch_out_local.astimezone(pytz.UTC)

            punch_record = PunchRecord(
                employee_id=employee_id,
                date=work_date,
                punch_in=punch_in_datetime,
                punch_out=punch_out_datetime,
                location_validation_status="VALID",
                punch_status="REGULARIZED",
                is_holiday=bool(reason_code and (str(reason_code.value if hasattr(reason_code, 'value') else reason_code) == str(RegularizationReason.CLIENT_HOLIDAY.value))),
                created_by_id=employee_id,  # System regularization
            )
            self.db.add(punch_record)

        # Calculate total hours if both times are available
        if punch_record.punch_in and punch_record.punch_out:
            time_diff = punch_record.punch_out - punch_record.punch_in
            punch_record.total_hours = Decimal(str(time_diff.total_seconds() / 3600))

        await self.db.flush()
        return punch_record

    async def _get_shift_info_for_date(
        self, employee_id: UUID, work_date: date
    ) -> tuple[str | None, str | None]:
        """
        Get shift information for a given employee and date.
        Returns tuple of (shift_code, shift_type) or (None, None) if not found.
        """
        # Get roster entry for the date
        result = await self.db.execute(
            select(RosterEntry)
            .options(selectinload(RosterEntry.shift))
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == work_date
                )
            )
        )
        roster_entry = result.scalar_one_or_none()

        if not roster_entry:
            return None, None

        shift_code = roster_entry.shift_code
        shift_type = roster_entry.shift.shift_type if roster_entry.shift else None

        return shift_code, shift_type

    async def _try_generate_compoff_for_regularization(
        self, employee_id: UUID, work_date: date, punch_record: PunchRecord, regularization_request: RegularizationRequest = None
    ):
        """
        Attempt to generate comp-off credit request if the regularized date qualifies.
        Qualifies for comp-off if:
        - Shift type is WO (Work On) or PH (Public Holiday)
        - Employee meets grade eligibility (checked inside auto_generate_compoff_credit_request)
        - CLIENT_HOLIDAY reason is NOT eligible for comp-off
        """
        try:
            # 1. CLIENT_HOLIDAY check: User explicitly mentioned this is not eligible for comp-off
            if regularization_request and regularization_request.reason_code == RegularizationReason.CLIENT_HOLIDAY:
                return

            # 2. Get shift information from roster
            shift_code, shift_type = await self._get_shift_info_for_date(employee_id, work_date)

            # Check if shift qualifies for comp-off (WO, PH, NH, GH) based on roster
            compoff_eligible_types = ["WO", "PH", "NH", "GH", "Work On", "Public Holiday", "National Holiday", "General Holiday", "HOLIDAY"]
            
            is_holiday_type = False
            is_wo_type = False

            if shift_type in compoff_eligible_types or shift_code in compoff_eligible_types:
                if any(x in (shift_type or "") or x in (shift_code or "") for x in ["WO", "Work On"]):
                    is_wo_type = True
                else:
                    is_holiday_type = True
            
            # 3. Fallback: Check Holiday table if roster doesn't specify holiday status
            # Important: We do NOT fallback to WO for weekends anymore if roster is missing
            if not is_holiday_type and not is_wo_type:
                from src.models.leave import Holiday
                from src.models.location import Location
                
                # Get employee state for holiday check
                emp_res = await self.db.execute(
                    select(Employee).where(Employee.id == employee_id)
                )
                emp = emp_res.scalar_one_or_none()
                emp_state = None
                if emp:
                    loc_id = emp.work_location_id or emp.base_location_id
                    if loc_id:
                        loc_res = await self.db.execute(select(Location.state).where(Location.id == loc_id))
                        emp_state = loc_res.scalar_one_or_none()
                
                # Query holiday table
                h_query = select(Holiday).where(
                    and_(
                        Holiday.holiday_date == work_date,
                        Holiday.is_active == True
                    )
                )
                h_res = await self.db.execute(h_query)
                day_holidays = h_res.scalars().all()
                
                for h in day_holidays:
                    is_national = not h.state or len(h.state) == 0 or "All States" in h.state
                    is_state_match = emp_state and h.state and emp_state in h.state
                    if is_national or is_state_match:
                        is_holiday_type = True
                        break

            # If it's neither an explicit week-off nor a matched holiday, it's not eligible
            if not is_holiday_type and not is_wo_type:
                return

            # 4. Check if punch record has both in and out times
            if not punch_record.punch_in or not punch_record.punch_out:
                return

            # Determine work_type for comp-off request
            if is_holiday_type:
                work_type = "HOLIDAY"
            elif is_wo_type:
                work_type = "WORK_ON"
            else:
                # Should not reach here due to checks above
                return

            # 5. Call auto_generate_compoff_credit_request
            await auto_generate_compoff_credit_request(
                session=self.db,
                employee_id=employee_id,
                punch_in=punch_record.punch_in,
                punch_out=punch_record.punch_out,
                work_type=work_type,
                source_punch_id=punch_record.punch_id
            )

            if compoff_request:
                pass # Successfully created comp-off credit request
            else:
                pass # Comp-off credit request not created (employee may not be eligible due to grade or hours worked)

        except Exception as e:
            # Log error but don't fail the regularization approval
            import traceback
            traceback.print_exc()

    async def _send_submission_notifications(self, request: RegularizationRequest):
        """Send notifications when regularization is submitted"""

        # Get employee and manager details
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()

        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one()

        employee_name = f"{employee.first_name} {employee.last_name}"
        manager_name = f"{manager.first_name} {manager.last_name}"

        # Send email notification to manager
        try:
            from src.services.workflow_email_service import WorkflowEmailService

            email_service = WorkflowEmailService(self.db)

            # Pass client_timezone to email service if available
            client_tz = getattr(self, 'client_timezone', None)
            email_result = await email_service.send_regularization_request_submitted(
                regularization_request=request, employee=employee, manager=manager, client_timezone=client_tz
            )

        except Exception as e:
            # Continue with in-app notifications even if email fails
            pass


        # Notification to employee (Information tab)
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Regularization Request Submitted",
            message=f"You submitted a regularization request for {request.regularization_date.strftime('%Y-%m-%d')}. Manager {manager_name} has been notified.",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Notification to manager (Action tab) - simplified to avoid property access issues
        # Format reason code properly
        reason_code = request.reason_code
        if hasattr(reason_code, 'value'):
            reason_text = reason_code.value.replace("_", " ").title()
        elif hasattr(reason_code, 'name'):
            reason_text = reason_code.name.replace("_", " ").title()
        else:
            reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()
        await create_async_notification(
            session=self.db,
            recipient_id=request.approver_id,
            title="Regularization Approval Required",
            message=f"Approval required: {employee_name} submitted a regularization for {request.regularization_date.strftime('%Y-%m-%d')} — reason: {reason_text}",
            notification_type="ACTION",
            category="ATTENDANCE_REGULARIZATION",
            action_text="Review Request",
            action_url=f"/approvals/inbox/{request.approval_request_id}",
            reference_type="regularization_request",
            reference_id=request.id,
            approval_request_id=request.approval_request_id,
        )

    async def _send_approval_notifications(self, request: RegularizationRequest):
        """Send notifications when regularization is approved"""
        # Get employee and manager details with relationships preloaded
        from sqlalchemy.orm import selectinload

        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()

        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one()
        manager_name = f"{manager.first_name} {manager.last_name}"

        # Notification to employee (Information tab)
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Regularization Request Approved",
            message=f"Your regularization for {request.regularization_date.strftime('%Y-%m-%d')} was approved by {manager_name}. Note: {request.decision_reason}",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Send email notification to employee
        try:
            from src.services.workflow_email_service import WorkflowEmailService
            from src.core.config import get_settings

            settings = get_settings()
            email_service = WorkflowEmailService(self.db)

            # Prepare template data for approval email
            # Format reason code properly
            reason_code = request.reason_code
            if hasattr(reason_code, 'value'):
                reason_text = reason_code.value.replace("_", " ").title()
            elif hasattr(reason_code, 'name'):
                reason_text = reason_code.name.replace("_", " ").title()
            else:
                reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

            template_data = {
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "date": request.regularization_date.strftime("%B %d, %Y"),
                "reason": reason_text,
                "location": "Office",  # Default location since location field doesn't exist
                "manager_name": manager_name,
                "approval_date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
                "decision_reason": request.decision_reason or "No additional notes provided",
                "employee_comment": request.employee_comment or "No additional comments provided",
                "portal_link": (
                    f"{settings.frontend_url}/attendance/regularization"
                    if hasattr(settings, "frontend_url") and settings.frontend_url
                    else "/attendance/regularization"
                ),
            }

            # Send approval email to employee
            email_success = await email_service.send_regularization_approved(
                regularization_request=request,
                employee=employee,
                manager=manager,
                template_data=template_data
            )

        except Exception as e:
            pass

    async def _send_rejection_notifications(self, request: RegularizationRequest):
        """Send notifications when regularization is rejected"""
        # Get employee and manager details with relationships preloaded
        from sqlalchemy.orm import selectinload

        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()

        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one()
        manager_name = f"{manager.first_name} {manager.last_name}"

        # Notification to employee (Information tab)
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Regularization Request Rejected",
            message=f"Your regularization for {request.regularization_date.strftime('%Y-%m-%d')} was rejected by {manager_name}. Reason: {request.decision_reason}",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Send email notification to employee
        try:
            from src.services.workflow_email_service import WorkflowEmailService
            from src.core.config import get_settings

            settings = get_settings()
            email_service = WorkflowEmailService(self.db)

            # Prepare template data for rejection email
            # Format reason code properly
            reason_code = request.reason_code
            if hasattr(reason_code, 'value'):
                reason_text = reason_code.value.replace("_", " ").title()
            elif hasattr(reason_code, 'name'):
                reason_text = reason_code.name.replace("_", " ").title()
            else:
                reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

            template_data = {
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "date": request.regularization_date.strftime("%B %d, %Y"),
                "reason": reason_text,
                "location": "Office",  # Default location since location field doesn't exist
                "manager_name": manager_name,
                "rejection_date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
                "decision_reason": request.decision_reason or "No specific reason provided",
                "employee_comment": request.employee_comment or "No additional comments provided",
                "portal_link": (
                    f"{settings.frontend_url}/attendance/regularization"
                    if hasattr(settings, "frontend_url") and settings.frontend_url
                    else "/attendance/regularization"
                ),
            }

            # Send rejection email to employee
            email_success = await email_service.send_regularization_rejected(
                regularization_request=request,
                employee=employee,
                manager=manager,
                template_data=template_data
            )

        except Exception as e:
            import traceback
            traceback.print_exc()

    async def _send_revocation_request_notifications(self, request: RegularizationRequest, approval_request: ApprovalRequest):
        """Send notifications when a revocation request is submitted"""
        from src.models.employee import Employee

        # Get employee and manager details
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()

        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one()

        employee_name = f"{employee.first_name} {employee.last_name}"
        manager_name = f"{manager.first_name} {manager.last_name}"

        # Notification to employee (Information tab)
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Revocation Request Submitted",
            message=f"You have requested to revoke your approved regularization for {request.regularization_date.strftime('%Y-%m-%d')}. Manager {manager_name} has been notified for approval.",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Notification to manager (Action tab)
        await create_async_notification(
            session=self.db,
            recipient_id=request.approver_id,
            title="Revocation Approval Required",
            message=f"Revocation Request: {employee_name} wants to revoke their approved regularization for {request.regularization_date.strftime('%Y-%m-%d')}.",
            notification_type="ACTION",
            category="ATTENDANCE_REGULARIZATION",
            action_text="Review Revocation",
            action_url=f"/approvals/inbox/{approval_request.id}",
            reference_type="regularization_request",
            reference_id=request.id,
            approval_request_id=approval_request.id,
        )

        # Send email notification
        try:
             from src.services.workflow_email_service import WorkflowEmailService
             email_service = WorkflowEmailService(self.db)
             await email_service.send_regularization_revocation_submitted(
                regularization_request=request,
                employee=employee,
                manager=manager
             )
        except Exception:
             pass

    async def _send_revocation_approval_notifications(self, request: RegularizationRequest, decision_reason: str):
        """Send notifications when a revocation request is approved"""
        from src.models.employee import Employee
        
        # Get employee details
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one_or_none()
        if not employee:
            return

        # Get manager details
        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one_or_none()
        manager_name = f"{manager.first_name} {manager.last_name}" if manager else "Your Manager"

        # In-app notification
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Revocation Request Approved",
            message=f"Your request to revoke regularization for {request.regularization_date.strftime('%Y-%m-%d')} was approved by {manager_name}.",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Email notification
        try:
             from src.services.workflow_email_service import WorkflowEmailService
             email_service = WorkflowEmailService(self.db)
             await email_service.send_regularization_revocation_approved(
                regularization_request=request,
                employee=employee,
                manager=manager,
                decision_reason=decision_reason
             )
        except Exception:
             pass

    async def _send_revocation_rejection_notifications(self, request: RegularizationRequest, decision_reason: str):
        """Send notifications when a revocation request is rejected"""
        from src.models.employee import Employee
        
        # Get employee details
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one_or_none()
        if not employee:
            return

        # Get manager details
        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one_or_none()
        manager_name = f"{manager.first_name} {manager.last_name}" if manager else "Your Manager"

        # In-app notification
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Revocation Request Rejected",
            message=f"Your request to revoke regularization for {request.regularization_date.strftime('%Y-%m-%d')} was rejected by {manager_name}. Reason: {decision_reason}",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Email notification
        try:
             from src.services.workflow_email_service import WorkflowEmailService
             email_service = WorkflowEmailService(self.db)
             await email_service.send_regularization_revocation_rejected(
                regularization_request=request,
                employee=employee,
                manager=manager,
                decision_reason=decision_reason
             )
        except Exception:
             pass

    async def get_regularization_history(
        self, employee_id: UUID, limit: int = 20, offset: int = 0
    ) -> list[RegularizationRequest]:
        """Get regularization history for an employee"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.approver))
            .where(RegularizationRequest.employee_id == employee_id)
            .order_by(desc(RegularizationRequest.created_at))
            .limit(limit)
            .offset(offset)
        )

        return result.scalars().all()

    async def get_pending_approvals(self, manager_id: UUID) -> list[RegularizationRequest]:
        """Get pending regularization requests for a manager"""
        from src.models.delegation import Delegation
        from src.core.enums import ModuleEnum
        
        # Validate inputs
        manager_id = validate.validate_uuid(manager_id, "Manager ID")
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.employee))
            .where(
                and_(
                    or_(
                        RegularizationRequest.approver_id == manager_id,
                        RegularizationRequest.approver_id.in_(
                            select(Delegation.delegator_id).where(
                                and_(
                                    Delegation.delegate_id == manager_id,
                                    Delegation.module == ModuleEnum.REGULARIZATION,
                                    Delegation.is_active == True,
                                    Delegation.start_date <= datetime.utcnow(),
                                    or_(
                                        Delegation.end_date.is_(None),
                                        Delegation.end_date >= datetime.utcnow()
                                    )
                                )
                            )
                        )
                    ),
                    RegularizationRequest.status == RegularizationStatus.PENDING,
                )
            )
            .order_by(desc(RegularizationRequest.created_at))
        )

        return result.scalars().all()

    async def get_all_regularization_requests_for_hr(
        self,
        current_user: Employee,
        from_date: date | None = None,
        to_date: date | None = None,
        status: RegularizationStatus | None = None,
        employee_email: str | None = None,
        employee_id: str | None = None,
        approver_name: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[RegularizationRequest], int]:
        """
        Get all regularization requests with filtering and pagination.
        For managers (non-HR/Admin), only returns requests where they are the approver.
        Returns tuple of (requests, total_count).
        """
        from sqlalchemy import func, or_

        # Build base query with joins
        query = (
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.employee),
                selectinload(RegularizationRequest.approver),
                selectinload(RegularizationRequest.approval_request),
            )
        )

        # Build filter conditions
        conditions = []

        # Role-based filtering: Managers only see their reportees' requests
        if not (current_user.is_hr or current_user.is_admin):
            from src.models.delegation import Delegation
            from src.core.enums import ModuleEnum
            from datetime import datetime
            current_time = datetime.utcnow()
            
            delegator_subquery = (
                select(Delegation.delegator_id)
                .where(
                    and_(
                        Delegation.delegate_id == current_user.id,
                        Delegation.module == ModuleEnum.REGULARIZATION,
                        Delegation.is_active == True,
                        Delegation.start_date <= current_time,
                        or_(
                            Delegation.end_date.is_(None),
                            Delegation.end_date >= current_time
                        )
                    )
                )
            )
            
            conditions.append(
                or_(
                    RegularizationRequest.approver_id == current_user.id,
                    RegularizationRequest.approver_id.in_(delegator_subquery)
                )
            )

        # Date filters
        if from_date:
            conditions.append(RegularizationRequest.regularization_date >= from_date)
        if to_date:
            conditions.append(RegularizationRequest.regularization_date <= to_date)

        # Status filter
        if status:
            if status == RegularizationStatus.PENDING:
                # If filtering by PENDING, include both PENDING and REVOKE_PENDING
                conditions.append(
                    or_(
                        RegularizationRequest.status == RegularizationStatus.PENDING,
                        RegularizationRequest.status == RegularizationStatus.REVOKE_PENDING
                    )
                )
            else:
                conditions.append(RegularizationRequest.status == status)

        # Employee email filter
        if employee_email:
            # Join with Employee table for email filtering
            query = query.join(
                Employee, RegularizationRequest.employee_id == Employee.id
            )
            conditions.append(Employee.email.ilike(f"%{employee_email}%"))

        # Employee ID filter
        if employee_id:
            # If not already joined, join with Employee table
            if not employee_email:
                query = query.join(
                    Employee, RegularizationRequest.employee_id == Employee.id
                )
            conditions.append(Employee.employee_id.ilike(f"%{employee_id}%"))

        # Approver name filter (searches both first name and last name)
        if approver_name:
            # Need to join the approver (which is also an Employee)
            from sqlalchemy.orm import aliased
            Approver = aliased(Employee)
            query = query.join(
                Approver, RegularizationRequest.approver_id == Approver.id
            )
            conditions.append(
                or_(
                    Approver.first_name.ilike(f"%{approver_name}%"),
                    Approver.last_name.ilike(f"%{approver_name}%"),
                )
            )

        # Apply all conditions
        if conditions:
            query = query.where(and_(*conditions))

        # Get total count before pagination
        count_query = select(func.count()).select_from(RegularizationRequest)
        if conditions:
            # Need to rebuild count query with same joins and filters
            count_query = select(func.count(RegularizationRequest.id))

            if employee_email or employee_id:
                count_query = count_query.select_from(RegularizationRequest).join(
                    Employee, RegularizationRequest.employee_id == Employee.id
                )
            else:
                count_query = count_query.select_from(RegularizationRequest)

            if approver_name:
                from sqlalchemy.orm import aliased
                Approver = aliased(Employee)
                count_query = count_query.join(
                    Approver, RegularizationRequest.approver_id == Approver.id
                )

            count_query = count_query.where(and_(*conditions))

        count_result = await self.db.execute(count_query)
        total_count = count_result.scalar()

        # Apply sorting and pagination
        # Sort by updated_at DESC so that revocation requests (which update the timestamp) appear at the top
        query = query.order_by(desc(RegularizationRequest.updated_at))
        query = query.limit(limit).offset(offset)

        # Execute query
        result = await self.db.execute(query)
        requests = result.scalars().all()

        return requests, total_count

    async def get_all_hr_managers(self) -> list[Employee]:
        """Get all employees who have both HR and Manager roles"""
        from sqlalchemy import select

        result = await self.db.execute(
            select(Employee).where(
                and_(
                    Employee.is_hr == True,
                    Employee.is_manager == True,
                    Employee.is_active == True,
                )
            )
        )
        return result.scalars().all()

    async def hr_approve_regularization_request(
        self,
        request_id: UUID,
        hr_user_id: UUID,
        decision_reason: str,
        approved_punch_in: time | None = None,
        approved_punch_out: time | None = None,
        client_timezone: str = "Asia/Kolkata",
    ) -> RegularizationRequest:
        """
        HR-specific approval for regularization request.
        Allows HR managers to approve ANY request, bypassing the approver check.
        Sends notifications to employee and ALL HR managers.
        """
        # Store client_timezone for use in notifications
        self.client_timezone = client_timezone

        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        hr_user_id = validate.validate_uuid(hr_user_id, "HR User ID")
        validate.validate_required_field(decision_reason, "Decision Reason")

        # Get the request
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.employee))
            .where(RegularizationRequest.id == request_id)
        )

        request = result.scalar_one_or_none()
        if not request:
            raise RegularizationError(
                "ERR_REQUEST_NOT_FOUND", f"Regularization request {request_id} not found"
            )

        # HR can approve both PENDING and REVOKE_PENDING requests
        if request.status not in [RegularizationStatus.PENDING, RegularizationStatus.REVOKE_PENDING]:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

        # If this is a revocation approval, handle the rollback logic
        if request.status == RegularizationStatus.REVOKE_PENDING:
            await self._execute_revocation(request, decision_reason)

            # Find the specific ApprovalRequest for this revocation
            rev_approval_result = await self.db.execute(
                select(ApprovalRequest).where(
                    and_(
                        ApprovalRequest.entity_id == request.id.int % 2147483647,
                        ApprovalRequest.entity_type == "regularization_revocation",
                        ApprovalRequest.status == ApprovalStatus.PENDING
                    )
                )
            )
            rev_approval_request = rev_approval_result.scalar_one_or_none()
            if rev_approval_request:
                rev_approval_request.status = ApprovalStatus.APPROVED
                rev_approval_request.completed_at = datetime.utcnow()
                await mark_approval_notifications_actioned(self.db, rev_approval_request.id)

            # Send HR-specific notifications
            await self._send_revocation_approval_notifications(
                request=request,
                decision_reason=f"{decision_reason} (Approved by HR: {hr_user_id})"
            )

            await self.db.commit()

            # Trigger attendance processing
            try:
                processing_service = AttendanceProcessingService(self.db)
                await processing_service.process_daily_attendance(
                    employee_id=request.employee_id,
                    attendance_date=request.regularization_date
                )
                await self.db.commit()
            except Exception:
                pass

            await self.db.refresh(request)
            return request

        # Use approved times or fallback to proposed times
        final_punch_in = approved_punch_in or request.proposed_punch_in
        final_punch_out = approved_punch_out or request.proposed_punch_out

        # Create or update punch record with timezone context
        punch_record = await self._create_or_update_punch_record(
            request.employee_id, request.regularization_date, final_punch_in, final_punch_out,
            client_timezone=client_timezone
        )

        # Update regularization request
        request.status = RegularizationStatus.APPROVED
        request.decision_reason = decision_reason
        request.approved_punch_in = final_punch_in
        request.approved_punch_out = final_punch_out
        request.processed_at = datetime.utcnow()
        request.punch_record_id = punch_record.punch_id
        # Note: approver_id stays as original manager, but processed by HR

        # Update approval request
        if request.approval_request_id:
            approval_result = await self.db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
            )
            approval_request = approval_result.scalar_one_or_none()
            if approval_request:
                approval_request.status = ApprovalStatus.APPROVED
                approval_request.completed_at = datetime.utcnow()

        # Increment quota usage
        is_grace_period = RegularizationService.is_grace_period_active(request.regularization_date)

        if request.reason_code != RegularizationReason.CLIENT_HOLIDAY and not is_grace_period:
            quota = await self.get_or_create_quota(request.employee_id, request.regularization_date)
            quota.regularizations_used += 1
            quota.updated_at = datetime.utcnow()
        else:
            if request.reason_code == RegularizationReason.CLIENT_HOLIDAY:
                pass
            else:
                pass

        # Try to generate comp-off credit request if applicable (WO/PH shifts)
        await self._try_generate_compoff_for_regularization(
            request.employee_id, request.regularization_date, punch_record, request
        )

        # Send HR-specific notifications (to employee and all HR managers)
        await self._send_hr_approval_notifications(request, hr_user_id)

        await self.db.commit()
        await self.db.refresh(request)

        return request

    async def hr_reject_regularization_request(
        self,
        request_id: UUID,
        hr_user_id: UUID,
        decision_reason: str,
        client_timezone: str = "Asia/Kolkata",
    ) -> RegularizationRequest:
        """
        HR-specific rejection for regularization request.
        Allows HR managers to reject ANY request, bypassing the approver check.
        Sends notifications to employee and ALL HR managers.
        """
        # Store client_timezone for use in notifications
        self.client_timezone = client_timezone

        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        hr_user_id = validate.validate_uuid(hr_user_id, "HR User ID")
        validate.validate_required_field(decision_reason, "Decision Reason")

        # Get the request
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.employee))
            .where(RegularizationRequest.id == request_id)
        )

        request = result.scalar_one_or_none()
        if not request:
            raise RegularizationError(
                "ERR_REQUEST_NOT_FOUND", f"Regularization request {request_id} not found"
            )

        # HR can reject both PENDING and REVOKE_PENDING requests
        if request.status not in [RegularizationStatus.PENDING, RegularizationStatus.REVOKE_PENDING]:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

        # If this is a revocation rejection, restore status to APPROVED
        if request.status == RegularizationStatus.REVOKE_PENDING:
            request.status = RegularizationStatus.APPROVED
            request.decision_reason = decision_reason
            request.processed_at = datetime.utcnow()

            # Find and update the associated ApprovalRequest
            rev_approval_result = await self.db.execute(
                select(ApprovalRequest).where(
                    and_(
                        ApprovalRequest.entity_id == request.id.int % 2147483647,
                        ApprovalRequest.entity_type == "regularization_revocation",
                        ApprovalRequest.status == ApprovalStatus.PENDING
                    )
                )
            )
            rev_approval_request = rev_approval_result.scalar_one_or_none()
            if rev_approval_request:
                rev_approval_request.status = ApprovalStatus.REJECTED
                rev_approval_request.completed_at = datetime.utcnow()
                await mark_approval_notifications_actioned(self.db, rev_approval_request.id)

            # Send rejection notifications
            await self._send_revocation_rejection_notifications(
                request=request,
                decision_reason=f"{decision_reason} (Rejected by HR: {hr_user_id})"
            )

            await self.db.commit()
            await self.db.refresh(request)
            return request

        # Update regularization request
        request.status = RegularizationStatus.REJECTED
        request.decision_reason = decision_reason
        request.processed_at = datetime.utcnow()

        # Update approval request
        if request.approval_request_id:
            approval_result = await self.db.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == request.approval_request_id)
            )
            approval_request = approval_result.scalar_one_or_none()
            if approval_request:
                approval_request.status = ApprovalStatus.REJECTED
                approval_request.completed_at = datetime.utcnow()

        # Send HR-specific notifications (to employee and all HR managers)
        await self._send_hr_rejection_notifications(request, hr_user_id)

        await self.db.commit()
        await self.db.refresh(request)

        return request

    async def _send_hr_approval_notifications(self, request: RegularizationRequest, hr_user_id: UUID):
        """Send notifications when regularization is approved by HR"""
        # Get employee, HR user, original approver, and all HR managers
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()

        hr_user_result = await self.db.execute(
            select(Employee).where(Employee.id == hr_user_id)
        )
        hr_user = hr_user_result.scalar_one()
        hr_user_name = f"{hr_user.first_name} {hr_user.last_name}"

        # Get original approver/manager
        original_approver = None
        if request.approver_id:
            approver_result = await self.db.execute(
                select(Employee).where(Employee.id == request.approver_id)
            )
            original_approver = approver_result.scalar_one_or_none()

        # Get all HR managers for email notification
        hr_managers = await self.get_all_hr_managers()

        # In-app notification to employee
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Regularization Request Approved by HR",
            message=f"Your regularization for {request.regularization_date.strftime('%Y-%m-%d')} was approved by HR ({hr_user_name}). Note: {request.decision_reason}",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Send email notification to employee
        try:
            from src.services.workflow_email_service import WorkflowEmailService
            from src.core.config import get_settings

            settings = get_settings()
            email_service = WorkflowEmailService(self.db)

            # Get client timezone from stored attribute or use default
            client_tz = getattr(self, 'client_timezone', None) or 'Asia/Kolkata'

            # Convert approval date to client timezone
            approval_date_formatted = email_service._convert_utc_to_timezone(
                datetime.utcnow(),
                client_tz
            )

            # Format reason code properly
            reason_code = request.reason_code
            if hasattr(reason_code, 'value'):
                reason_text = reason_code.value.replace("_", " ").title()
            elif hasattr(reason_code, 'name'):
                reason_text = reason_code.name.replace("_", " ").title()
            else:
                reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

            template_data = {
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "date": request.regularization_date.strftime("%B %d, %Y"),
                "reason": reason_text,
                "location": "Office",
                "manager_name": f"HR Team",  # Changed from manager to HR Team
                "approved_by": f"{hr_user_name} (HR)",  # New field to show who approved
                "approval_date": approval_date_formatted,  # Now using client timezone
                "decision_reason": request.decision_reason,  # Removed [HR Approved] prefix
                "employee_comment": request.employee_comment or "No additional comments provided",
                "portal_link": (
                    f"{settings.frontend_url}/attendance/regularization"
                    if hasattr(settings, "frontend_url") and settings.frontend_url
                    else "/attendance/regularization"
                ),
                "is_hr_action": True,  # Flag to indicate this is HR action
            }

            # Build CC list: HR user + original approver
            cc_employees = []
            if hr_user and hr_user.email:
                cc_employees.append(hr_user)
            if original_approver and original_approver.email and original_approver.id != hr_user_id:
                cc_employees.append(original_approver)

            # Send approval email to employee with CC to HR and original approver
            email_success = await email_service.email_service.send_workflow_email(
                template_name="regularization_approved",
                to_employee=employee,
                template_data=template_data,
                cc_employees=cc_employees,
                manager=hr_user,
            )

            # Send notification emails to all HR managers
            for hr_manager in hr_managers:
                if not hr_manager.email:
                    continue

                hr_template_data = {
                    "hr_manager_name": f"{hr_manager.first_name} {hr_manager.last_name}",
                    "employee_name": f"{employee.first_name} {employee.last_name}",
                    "employee_id": employee.employee_id,
                    "date": request.regularization_date.strftime("%B %d, %Y"),
                    "reason": reason_text,
                    "approved_by_hr": hr_user_name,
                    "approval_date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
                    "decision_reason": request.decision_reason,
                    "employee_comment": request.employee_comment or "No additional comments provided",
                    "portal_link": (
                        f"{settings.frontend_url}/regularization/hr-admin/all-requests"
                        if hasattr(settings, "frontend_url") and settings.frontend_url
                        else "/regularization/hr-admin/all-requests"
                    ),
                }

                # Send FYI email to HR managers
                try:
                    await email_service.send_email(
                        to_email=hr_manager.email,
                        subject=f"Regularization Approved by HR - {employee.first_name} {employee.last_name}",
                        template_name="hr_regularization_approved_notification.html",
                        template_data=hr_template_data
                    )
                except Exception as e:
                    pass

        except Exception as e:
            pass

    async def _send_hr_rejection_notifications(self, request: RegularizationRequest, hr_user_id: UUID):
        """Send notifications when regularization is rejected by HR"""
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()

        hr_user_result = await self.db.execute(
            select(Employee).where(Employee.id == hr_user_id)
        )
        hr_user = hr_user_result.scalar_one()
        hr_user_name = f"{hr_user.first_name} {hr_user.last_name}"

        # Get original approver/manager
        original_approver = None
        if request.approver_id:
            approver_result = await self.db.execute(
                select(Employee).where(Employee.id == request.approver_id)
            )
            original_approver = approver_result.scalar_one_or_none()

        # Get all HR managers for email notification
        hr_managers = await self.get_all_hr_managers()

        # In-app notification to employee
        await create_async_notification(
            session=self.db,
            recipient_id=request.employee_id,
            title="Regularization Request Rejected by HR",
            message=f"Your regularization for {request.regularization_date.strftime('%Y-%m-%d')} was rejected by HR ({hr_user_name}). Reason: {request.decision_reason}",
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            reference_type="regularization_request",
            reference_id=request.id,
        )

        # Send email notification to employee
        try:
            from src.services.workflow_email_service import WorkflowEmailService
            from src.core.config import get_settings

            settings = get_settings()
            email_service = WorkflowEmailService(self.db)

            # Get client timezone from stored attribute or use default
            client_tz = getattr(self, 'client_timezone', None) or 'Asia/Kolkata'

            # Convert rejection date to client timezone
            rejection_date_formatted = email_service._convert_utc_to_timezone(
                datetime.utcnow(),
                client_tz
            )

            # Format reason code properly
            reason_code = request.reason_code
            if hasattr(reason_code, 'value'):
                reason_text = reason_code.value.replace("_", " ").title()
            elif hasattr(reason_code, 'name'):
                reason_text = reason_code.name.replace("_", " ").title()
            else:
                reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

            template_data = {
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "date": request.regularization_date.strftime("%B %d, %Y"),
                "reason": reason_text,
                "location": "Office",
                "manager_name": f"HR Team",  # Changed from manager to HR Team
                "rejected_by": f"{hr_user_name} (HR)",  # New field to show who rejected
                "rejection_date": rejection_date_formatted,  # Now using client timezone
                "decision_reason": request.decision_reason,  # Removed [HR Rejected] prefix
                "employee_comment": request.employee_comment or "No additional comments provided",
                "portal_link": (
                    f"{settings.frontend_url}/attendance/regularization"
                    if hasattr(settings, "frontend_url") and settings.frontend_url
                    else "/attendance/regularization"
                ),
                "is_hr_action": True,  # Flag to indicate this is HR action
            }

            # Build CC list: HR user + original approver
            cc_employees = []
            if hr_user and hr_user.email:
                cc_employees.append(hr_user)
            if original_approver and original_approver.email and original_approver.id != hr_user_id:
                cc_employees.append(original_approver)

            # Send rejection email to employee with CC to HR and original approver
            email_success = await email_service.email_service.send_workflow_email(
                template_name="regularization_rejected",
                to_employee=employee,
                template_data=template_data,
                cc_employees=cc_employees,
                manager=hr_user,
            )

            # Send notification emails to all HR managers
            for hr_manager in hr_managers:
                if not hr_manager.email:
                    continue

                hr_template_data = {
                    "hr_manager_name": f"{hr_manager.first_name} {hr_manager.last_name}",
                    "employee_name": f"{employee.first_name} {employee.last_name}",
                    "employee_id": employee.employee_id,
                    "date": request.regularization_date.strftime("%B %d, %Y"),
                    "reason": reason_text,
                    "rejected_by_hr": hr_user_name,
                    "rejection_date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
                    "decision_reason": request.decision_reason,
                    "employee_comment": request.employee_comment or "No additional comments provided",
                    "portal_link": (
                        f"{settings.frontend_url}/regularization/hr-admin/all-requests"
                        if hasattr(settings, "frontend_url") and settings.frontend_url
                        else "/regularization/hr-admin/all-requests"
                    ),
                }

                # Send FYI email to HR managers
                try:
                    await email_service.send_email(
                        to_email=hr_manager.email,
                        subject=f"Regularization Rejected by HR - {employee.first_name} {employee.last_name}",
                        template_name="hr_regularization_rejected_notification.html",
                        template_data=hr_template_data
                    )
                except Exception as e:
                    pass

        except Exception as e:
            pass


async def handle_approval_status_change(
    session: AsyncSession,
    approval_request_id: int,
    new_status: ApprovalStatus,
    approver_id: UUID = None,
    decision_reason: str = None,
    is_revocation: bool = False,
):
    """
    Handle regularization approval status change.
    Called by the approval router when manager approves/rejects.
    """
    # Validate inputs
    if approver_id:
        approver_id = validate.validate_uuid(approver_id, "Approver ID")

    # Get the regularization request
    if not is_revocation:
        result = await session.execute(
            select(RegularizationRequest).where(
                RegularizationRequest.approval_request_id == approval_request_id
            )
        )
        request = result.scalar_one_or_none()
    else:
        # For revocation, we need to find the request where hash(str(id)) matches entity_id
        # We also look for the specific ApprovalRequest to get the entity_id
        app_result = await session.execute(
            select(ApprovalRequest).where(ApprovalRequest.id == approval_request_id)
        )
        app_req = app_result.scalar_one_or_none()
        if not app_req:
            raise ValueError(f"Approval request {approval_request_id} not found")
        
        # Get all REVOKE_PENDING requests for this requester
        reg_result = await session.execute(
            select(RegularizationRequest).where(
                and_(
                    RegularizationRequest.status == RegularizationStatus.REVOKE_PENDING,
                    RegularizationRequest.employee_id == app_req.requester_id
                )
            )
        )
        reg_requests = reg_result.scalars().all()
        request = None
        for r in reg_requests:
            if r.id.int % 2147483647 == app_req.entity_id:
                request = r
                break

    if not request:
        raise ValueError(
            f"No regularization request found for approval_request_id {approval_request_id}"
        )

    # Create service instance to use the methods
    service = RegularizationService(session)

    if new_status == ApprovalStatus.APPROVED:
        await service.approve_regularization_request(
            request.id, approver_id or request.approver_id, decision_reason or "Approved via approval system"
        )
    elif new_status == ApprovalStatus.REJECTED:
        await service.reject_regularization_request(
            request.id, approver_id or request.approver_id, decision_reason or "Rejected via approval system"
        )
