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
from sqlalchemy import and_, desc, or_, select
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
from src.services.compoff_service import auto_generate_compoff_credit_request, create_async_notification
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
                    RosterEntry.is_processed,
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

        eligible_days = []

        # Process each roster entry to determine eligible days for regularization
        # ALL shifts are eligible EXCEPT PH (Public Holiday) and approved leaves
        for entry in roster_entries:
            # Skip if this date has an approved leave
            if entry.roster_date in leave_dates:
                continue

            # CHANGED: Exclude ONLY PH (Public Holiday) shifts
            # All other shifts (WO, GH, regular working shifts, etc.) are eligible for regularization
            excluded_shift_codes = ["PH", "Public Holiday"]

            # Check if shift is excluded (PH only)
            is_excluded = False
            if entry.shift_code and entry.shift_code in excluded_shift_codes:
                is_excluded = True
            elif entry.shift and entry.shift.shift_type in ["PH", "Public Holiday"]:
                is_excluded = True

            # Add to eligible days if not excluded
            if not is_excluded:
                eligible_days.append(entry.roster_date)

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
            print(f"📋 ELIGIBILITY_DEBUG: Grace period ACTIVE - Extended eligibility till {GRACE_PERIOD_END}")
        else:
            # After grace period: 60-day lookback window
            lookback_start = current_date - timedelta(
                days=60
            )  # Look back 60 days to get all eligible working days
            end_date = current_date - timedelta(days=1)  # Exclude today
            # COMMENTED OUT: Payroll cycle restriction - Allow full 60-day lookback
            # start_date = max(lookback_start, cycle_start)
            start_date = lookback_start
            print(f"📋 ELIGIBILITY_DEBUG: Grace period ENDED - 60-day lookback window applies")

        print(f"📋 ELIGIBILITY_DEBUG: Current date: {current_date}")
        print(f"📋 ELIGIBILITY_DEBUG: Payroll cycle: {cycle_year}-{cycle_month} ({cycle_start} to {cycle_end})")
        print(f"📋 ELIGIBILITY_DEBUG: Lookback range: {lookback_start} to {end_date}")
        print(f"📋 ELIGIBILITY_DEBUG: Constrained range: {start_date} to {end_date}")

        # Get eligible days (ALL shifts EXCEPT PH and approved leaves) in the constrained range
        eligible_days = await self.get_working_days_in_range(employee_id, start_date, end_date)

        # Show ALL eligible days from the lookback period (no 15-day limit)
        if grace_period_active:
            eligible_working_days = eligible_days  # No limit during grace period
            print(f"📋 ELIGIBILITY_DEBUG: Grace period - Showing all {len(eligible_days)} eligible days (all shifts except PH)")
        else:
            eligible_working_days = eligible_days  # Show all days within 60-day lookback
            print(f"📋 ELIGIBILITY_DEBUG: Normal period - Showing all {len(eligible_working_days)} eligible days from 60-day lookback (all shifts except PH)")

        eligible_dates = []

        for work_date in eligible_working_days:

            # Check if there's already a pending or approved regularization for this date
            # For CLIENT_HOLIDAY: Skip if approved (already regularized, shouldn't appear again)
            # For other types: Skip if pending (can resubmit after rejection)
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

            # Use first() to handle potential legacy duplicates gracefully
            existing_req = existing_request.scalars().first()
            if existing_req:
                # Skip if there's already a pending or approved request
                # Approved CLIENT_HOLIDAY should not appear in eligible dates
                continue

            # Check for incomplete punches (order by latest created to get most recent record)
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

            if missing_fields or is_low_hours:
                # Get shift information for this date (order by latest created to get most recent entry)
                # Use same filters as shift-details endpoint to ensure consistency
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
                            RosterEntry.is_processed == True,
                        )
                    )
                    .order_by(
                        RosterEntry.is_manual_override.desc(),
                        RosterEntry.created_at.desc()
                    )
                )

                roster_entry = shift_info.scalars().first()
                shift_details = None

                if roster_entry and roster_entry.shift:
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

                # Only add to eligible dates if shift information is available
                # This ensures consistency with shift-details endpoint
                if shift_details:
                    eligible_dates.append(
                        {
                            "date": work_date,
                            "missing_fields": missing_fields,
                            "existing_punch_in": punch_record.punch_in.time() if punch_record and punch_record.punch_in else None,
                            "existing_punch_out": punch_record.punch_out.time() if punch_record and punch_record.punch_out else None,
                            "total_working_hours": total_working_hours if punch_record and punch_record.punch_in and punch_record.punch_out else None,
                            "is_low_hours": is_low_hours,
                            "shift_info": shift_details,
                        }
                    )

        return eligible_dates

    async def get_or_create_quota(
        self, employee_id: UUID, target_date: date = None
    ) -> RegularizationQuota:
        """Get or create regularization quota for employee's current payroll cycle"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        print(f"📋 QUOTA_DEBUG: Getting/creating quota for employee {employee_id}")
        if target_date is None:
            target_date = RegularizationService.get_current_app_date()
        print(f"📋 QUOTA_DEBUG: Target date: {target_date}")

        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(target_date)
        print(f"📋 QUOTA_DEBUG: Payroll cycle: {cycle_year}-{cycle_month}")

        # Try to get existing quota
        print("📋 QUOTA_DEBUG: Checking for existing quota...")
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
        print(f"📋 QUOTA_DEBUG: Existing quota found: {quota is not None}")

        if quota is None:
            print("📋 QUOTA_DEBUG: Creating new quota...")
            # Create new quota for this cycle
            quota = RegularizationQuota(
                employee_id=employee_id,
                payroll_cycle_year=cycle_year,
                payroll_cycle_month=cycle_month,
                regularizations_used=0,
                regularizations_limit=7,
            )
            self.db.add(quota)
            print("📋 QUOTA_DEBUG: New quota added to session, committing...")
            await self.db.commit()
            print("📋 QUOTA_DEBUG: Quota committed, refreshing...")
            await self.db.refresh(quota)
            print(f"📋 QUOTA_DEBUG: New quota created successfully with ID: {quota.id}")

        print(
            f"📋 QUOTA_DEBUG: Returning quota: {quota.regularizations_used}/{quota.regularizations_limit}"
        )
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

        print(
            f"🔍 VALIDATE_DEBUG: Starting validation for employee {employee_id}, date {regularization_date}"
        )
        current_date = RegularizationService.get_current_app_date(client_timezone)
        print(f"🔍 VALIDATE_DEBUG: Current date calculated: {current_date}")

        # 1. Check if date is not today or future
        if regularization_date >= current_date:
            raise RegularizationError(
                "ERR_INVALID_DATE",
                "Cannot regularize attendance for today or future dates",
                {"date": regularization_date.isoformat()},
            )

        # 2. Check if date is within the last 60 days with mapped shifts
        print("🔍 VALIDATE_DEBUG: Fetching eligible dates...")
        eligible_dates = await self.get_eligible_dates_for_regularization(
            employee_id, current_date, client_timezone
        )
        print(f"🔍 VALIDATE_DEBUG: Found {len(eligible_dates)} eligible dates")

        eligible_date_list = [ed["date"] for ed in eligible_dates]
        if regularization_date not in eligible_date_list:
            raise RegularizationError(
                "ERR_NOT_ELIGIBLE_DATE",
                f"Date {regularization_date} is not eligible for regularization. All shifts from the last 60 days can be regularized except PH (Public Holiday) shifts and days with approved leaves.",
                {
                    "date": regularization_date.isoformat(),
                    "eligible_dates": [d.isoformat() for d in eligible_date_list],
                },
            )

        # 3. Check if there's an incomplete punch for this date
        print("🔍 VALIDATE_DEBUG: Checking for incomplete punches...")
        incomplete_punch = await self.get_incomplete_punches(employee_id, regularization_date)
        print(f"🔍 VALIDATE_DEBUG: Incomplete punch result: {incomplete_punch is not None}")

        # Allow submission for incomplete punch records OR days with insufficient working hours
        target_date_info = next(
            (ed for ed in eligible_dates if ed["date"] == regularization_date), None
        )
        if not target_date_info or (not target_date_info["missing_fields"] and not target_date_info.get("is_low_hours", False)):
            raise RegularizationError(
                "ERR_NO_INCOMPLETE_PUNCH",
                f"No incomplete punch or insufficient working hours found for {regularization_date}. Regularization is only allowed for dates within the last 60 days with mapped shifts (excluding PH) that have incomplete punch records or less than 8 working hours.",
                {"date": regularization_date.isoformat()},
            )

        # 4. Check for duplicate active regularization requests
        print("🔍 VALIDATE_DEBUG: Checking for duplicate requests...")
        existing_request = await self.db.execute(
            select(RegularizationRequest).where(
                and_(
                    RegularizationRequest.employee_id == employee_id,
                    RegularizationRequest.regularization_date == regularization_date,
                    RegularizationRequest.status.in_([RegularizationStatus.PENDING, RegularizationStatus.APPROVED]),
                )
            )
        )
        print("🔍 VALIDATE_DEBUG: Duplicate request check completed")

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
            print("🔍 VALIDATE_DEBUG: Checking quota (grace period ended)...")
            quota = await self.get_or_create_quota(employee_id, regularization_date)
            print(
                f"🔍 VALIDATE_DEBUG: Quota check completed: {quota.regularizations_used}/{quota.regularizations_limit}"
            )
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
                print("🔍 VALIDATE_DEBUG: Skipping quota check for CLIENT_HOLIDAY request")
            else:
                print("🔍 VALIDATE_DEBUG: Skipping quota check - Grace period active until Oct 20, 2025")

        # 6. Validate proposed times if provided
        print("🔍 VALIDATE_DEBUG: Validating proposed times...")
        if proposed_punch_in and proposed_punch_out:
            print(
                f"🔍 VALIDATE_DEBUG: Punch in: {proposed_punch_in}, Punch out: {proposed_punch_out}"
            )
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
                print("🔍 VALIDATE_DEBUG: CLIENT_HOLIDAY detected - Allowing 0 hours duration")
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

        print("🚨🚨🚨 REGULARIZATION SUBMISSION STARTED 🚨🚨🚨")
        print(f"🔍 SUBMIT_DEBUG: Starting regularization submission for employee {employee_id}")
        print(f"🔍 SUBMIT_DEBUG: Date: {regularization_date}, Reason: {reason_code}")
        print("🚨🚨🚨 SQL DEBUG DISABLED - SHOULD SEE EMAIL DEBUG LOGS 🚨🚨🚨")

        # Get employee details with manager info preloaded
        print("🔍 SUBMIT_DEBUG: Fetching employee details...")
        from sqlalchemy.orm import selectinload

        employee_result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.manager_l1))  # Preload manager relationship if exists
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise RegularizationError("ERR_EMPLOYEE_NOT_FOUND", f"Employee {employee_id} not found")

        print(f"🔍 SUBMIT_DEBUG: Employee found: {employee.employee_id}")

        # Validate the request
        print("🔍 SUBMIT_DEBUG: Starting validation...")
        await self.validate_regularization_request(
            employee_id, regularization_date, proposed_punch_in, proposed_punch_out, client_timezone, reason_code
        )
        print("🔍 SUBMIT_DEBUG: Validation completed successfully")

        # Get manager for approval
        print("🔍 SUBMIT_DEBUG: Checking manager assignment...")
        if not employee.manager_l1_id:
            print("🔍 SUBMIT_DEBUG: ERROR - No manager found for employee")
            raise RegularizationError(
                "ERR_NO_MANAGER",
                f"No manager (manager_l1_id) found for employee {employee.employee_id}. Cannot route approval request.",
            )
        print(f"🔍 SUBMIT_DEBUG: Manager found: {employee.manager_l1_id}")

        # Get payroll cycle
        print("🔍 SUBMIT_DEBUG: Calculating payroll cycle...")
        cycle_year, cycle_month = RegularizationService.get_payroll_cycle(regularization_date)
        print(f"🔍 SUBMIT_DEBUG: Payroll cycle: {cycle_year}-{cycle_month}")

        # Create approval request first
        print("🔍 SUBMIT_DEBUG: Creating approval request...")
        approval_request = ApprovalRequest(
            workflow_id=1,  # Assuming workflow ID 1 for regularization
            requester_id=employee_id,
            entity_type="regularization",
            entity_id=0,  # Will be updated after creating regularization request
            status=ApprovalStatus.PENDING,
            request_data='{"type": "regularization"}',
        )
        self.db.add(approval_request)
        print("🔍 SUBMIT_DEBUG: Approval request added to session, flushing...")
        await self.db.flush()  # Get the ID
        print(f"🔍 SUBMIT_DEBUG: Approval request flushed successfully, ID: {approval_request.id}")

        # Create regularization request
        print("🔍 SUBMIT_DEBUG: Creating regularization request...")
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
        print("🔍 SUBMIT_DEBUG: Regularization request added to session, flushing...")
        await self.db.flush()
        print(
            f"🔍 SUBMIT_DEBUG: Regularization request flushed successfully, ID: {regularization_request.id}"
        )

        # Update approval request with regularization entity_id
        # Convert UUID to integer hash since entity_id expects integer
        print("🔍 SUBMIT_DEBUG: Updating approval request entity_id...")
        approval_request.entity_id = (
            abs(hash(str(regularization_request.id))) % 2147483647
        )  # Ensure it fits in Integer range
        print(f"🔍 SUBMIT_DEBUG: Entity ID set to: {approval_request.entity_id}")

        # Send notifications but don't commit yet - let the caller handle commit
        print("🔍 SUBMIT_DEBUG: Starting notification process...")
        await self._send_submission_notifications(regularization_request)
        print("🔍 SUBMIT_DEBUG: Notifications sent, flushing session...")
        await self.db.flush()  # Ensure ID is generated but don't commit
        print("🔍 SUBMIT_DEBUG: Session flushed after notifications")

        # Before returning, refresh the request with preloaded relationships
        print("🔍 SUBMIT_DEBUG: Refreshing request with relationships...")
        refreshed_result = await self.db.execute(
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.employee),
                selectinload(RegularizationRequest.approver),
            )
            .where(RegularizationRequest.id == regularization_request.id)
        )
        final_request = refreshed_result.scalar_one()
        print("🔍 SUBMIT_DEBUG: Request refreshed with relationships loaded")
        print("🔍 SUBMIT_DEBUG: Regularization submission completed successfully!")
        return final_request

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

        if request.status != RegularizationStatus.PENDING:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

        if request.approver_id != approver_id:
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

        # Increment quota usage
        # Exemptions: CLIENT_HOLIDAY (always) OR during grace period (until Oct 20, 2025)
        is_grace_period = RegularizationService.is_grace_period_active(request.regularization_date)

        if request.reason_code != RegularizationReason.CLIENT_HOLIDAY and not is_grace_period:
            quota = await self.get_or_create_quota(request.employee_id, request.regularization_date)
            quota.regularizations_used += 1
            quota.updated_at = datetime.utcnow()
            print(f"📊 QUOTA_INCREMENT: Quota incremented for non-grace period request")
        else:
            if request.reason_code == RegularizationReason.CLIENT_HOLIDAY:
                print(f"📊 QUOTA_INCREMENT: Skipping quota increment for CLIENT_HOLIDAY")
            else:
                print(f"📊 QUOTA_INCREMENT: Skipping quota increment - Grace period active")

        # Try to generate comp-off credit request if applicable (WO/PH shifts)
        await self._try_generate_compoff_for_regularization(
            request.employee_id, request.regularization_date, punch_record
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
        self, request_id: UUID, approver_id: UUID, decision_reason: str
    ) -> RegularizationRequest:
        """Reject a regularization request with mandatory reason"""
        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        approver_id = validate.validate_uuid(approver_id, "Approver ID")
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

        if request.status != RegularizationStatus.PENDING:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

        if request.approver_id != approver_id:
            raise RegularizationError(
                "ERR_UNAUTHORIZED_APPROVER",
                f"User {approver_id} is not authorized to reject this request",
            )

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

        # Send notifications before commit
        await self._send_rejection_notifications(request)

        await self.db.commit()
        await self.db.refresh(request)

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
        """Create or update punch record with regularized times"""
        import pytz

        # Get timezone object for conversion
        try:
            tz = pytz.timezone(client_timezone)
        except Exception:
            # Fallback to IST if invalid timezone
            tz = pytz.timezone("Asia/Kolkata")
        # Try to get existing punch record
        result = await self.db.execute(
            select(PunchRecord)
            .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == work_date))
            .order_by(PunchRecord.created_at.desc())
        )

        punch_record = result.scalars().first()

        if punch_record:
            # Update existing record
            if punch_in:
                # Convert IST to UTC
                punch_in_local = tz.localize(datetime.combine(work_date, punch_in))
                punch_record.punch_in = punch_in_local.astimezone(pytz.UTC)

            if punch_out:
                # Handle next day punch out for night shifts
                punch_out_date = work_date
                if punch_in and punch_out < punch_in:
                    punch_out_date = work_date + timedelta(days=1)

                # Convert IST to UTC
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
                # Convert IST to UTC
                punch_in_local = tz.localize(datetime.combine(work_date, punch_in))
                punch_in_datetime = punch_in_local.astimezone(pytz.UTC)

            if punch_out:
                punch_out_date = work_date
                if punch_in and punch_out < punch_in:
                    punch_out_date = work_date + timedelta(days=1)

                # Convert IST to UTC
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
        self, employee_id: UUID, work_date: date, punch_record: PunchRecord
    ):
        """
        Attempt to generate comp-off credit request if the regularized date qualifies.
        Qualifies for comp-off if:
        - Shift type is WO (Work On) or PH (Public Holiday)
        - Employee meets grade eligibility (checked inside auto_generate_compoff_credit_request)
        """
        try:
            # Get shift information for the work date
            shift_code, shift_type = await self._get_shift_info_for_date(employee_id, work_date)

            if not shift_type:
                print(f"🔍 COMPOFF_REGULARIZATION: No shift type found for employee {employee_id} on {work_date}")
                return

            # Check if shift qualifies for comp-off (WO or PH)
            compoff_eligible_types = ["WO", "PH", "Work On", "Public Holiday"]

            if shift_type not in compoff_eligible_types and shift_code not in compoff_eligible_types:
                print(f"🔍 COMPOFF_REGULARIZATION: Shift type '{shift_type}' (code: '{shift_code}') does not qualify for comp-off on {work_date}")
                return

            # Check if punch record has both in and out times
            if not punch_record.punch_in or not punch_record.punch_out:
                print(f"⚠️ COMPOFF_REGULARIZATION: Cannot generate comp-off - incomplete punch record for {work_date}")
                return

            print(f"✅ COMPOFF_REGULARIZATION: Date {work_date} qualifies for comp-off (shift_type: {shift_type}, shift_code: {shift_code})")

            # Determine work_type for comp-off request
            if shift_type in ["PH", "Public Holiday"] or shift_code in ["PH", "Public Holiday"]:
                work_type = "PUBLIC_HOLIDAY"
            elif shift_type in ["WO", "Work On"] or shift_code in ["WO", "Work On"]:
                work_type = "WORK_ON"
            else:
                work_type = shift_type.upper().replace(" ", "_")

            # Call auto_generate_compoff_credit_request
            compoff_request = await auto_generate_compoff_credit_request(
                session=self.db,
                employee_id=employee_id,
                punch_in=punch_record.punch_in,
                punch_out=punch_record.punch_out,
                work_type=work_type,
                source_punch_id=punch_record.punch_id
            )

            if compoff_request:
                print(f"✅ COMPOFF_REGULARIZATION: Successfully created comp-off credit request {compoff_request.id} for regularization on {work_date}")
            else:
                print(f"ℹ️ COMPOFF_REGULARIZATION: Comp-off credit request not created (employee may not be eligible due to grade or hours worked)")

        except Exception as e:
            # Log error but don't fail the regularization approval
            print(f"❌ COMPOFF_REGULARIZATION_ERROR: Failed to generate comp-off for {work_date}: {str(e)}")
            import traceback
            traceback.print_exc()

    async def _send_submission_notifications(self, request: RegularizationRequest):
        """Send notifications when regularization is submitted"""
        print(f"📨 NOTIFY_DEBUG: Starting submission notifications for request {request.id}")

        # Get employee and manager details
        print(f"📨 NOTIFY_DEBUG: Fetching employee details for ID: {request.employee_id}")
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        )
        employee = employee_result.scalar_one()
        print(f"📨 NOTIFY_DEBUG: Employee found: {employee.first_name} {employee.last_name}")

        print(f"📨 NOTIFY_DEBUG: Fetching manager details for ID: {request.approver_id}")
        manager_result = await self.db.execute(
            select(Employee).where(Employee.id == request.approver_id)
        )
        manager = manager_result.scalar_one()
        print(f"📨 NOTIFY_DEBUG: Manager found: {manager.first_name} {manager.last_name}")

        employee_name = f"{employee.first_name} {employee.last_name}"
        manager_name = f"{manager.first_name} {manager.last_name}"
        print(
            f"📨 NOTIFY_DEBUG: Names prepared - Employee: {employee_name}, Manager: {manager_name}"
        )

        # Send email notification to manager
        print("📨 NOTIFY_DEBUG: ==================== EMAIL WORKFLOW START ====================")
        print(f"📨 NOTIFY_DEBUG: Attempting to send email notification to manager...")
        print(f"📨 NOTIFY_DEBUG: Employee: {employee.first_name} {employee.last_name} ({employee.email})")
        print(f"📨 NOTIFY_DEBUG: Manager: {manager.first_name} {manager.last_name} ({manager.email})")
        print(f"📨 NOTIFY_DEBUG: Request ID: {request.id}")
        print(f"📨 NOTIFY_DEBUG: Request Date: {request.regularization_date}")
        print(f"📨 NOTIFY_DEBUG: Request Reason: {request.reason_code}")

        try:
            print("📨 NOTIFY_DEBUG: Importing WorkflowEmailService...")
            from src.services.workflow_email_service import WorkflowEmailService

            print("📨 NOTIFY_DEBUG: Creating WorkflowEmailService instance...")
            email_service = WorkflowEmailService(self.db)

            print("📨 NOTIFY_DEBUG: Calling send_regularization_request_submitted...")
            # Pass client_timezone to email service if available
            client_tz = getattr(self, 'client_timezone', None)
            email_result = await email_service.send_regularization_request_submitted(
                regularization_request=request, employee=employee, manager=manager, client_timezone=client_tz
            )

            print(f"📨 NOTIFY_DEBUG: Email service returned: {email_result}")

            if email_result:
                print("📨 NOTIFY_DEBUG: ✅ Email notification sent to manager successfully!")
            else:
                print("📨 NOTIFY_DEBUG: ❌ Email service returned False - email failed")

        except Exception as e:
            print(f"📨 NOTIFY_DEBUG: ❌ CRITICAL ERROR - Failed to send email notification: {str(e)}")
            print(f"📨 NOTIFY_DEBUG: Exception type: {type(e).__name__}")
            import traceback
            print(f"📨 NOTIFY_DEBUG: Full traceback: {traceback.format_exc()}")
            # Continue with in-app notifications even if email fails

        print("📨 NOTIFY_DEBUG: ==================== EMAIL WORKFLOW END ====================")


        # Notification to employee (Information tab)
        print("📨 NOTIFY_DEBUG: Creating employee notification...")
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
        print("📨 NOTIFY_DEBUG: Employee notification created successfully")

        # Notification to manager (Action tab) - simplified to avoid property access issues
        print("📨 NOTIFY_DEBUG: Creating manager notification...")
        # Format reason code properly
        reason_code = request.reason_code
        if hasattr(reason_code, 'value'):
            reason_text = reason_code.value.replace("_", " ").title()
        elif hasattr(reason_code, 'name'):
            reason_text = reason_code.name.replace("_", " ").title()
        else:
            reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()
        print(f"📨 NOTIFY_DEBUG: Reason text: {reason_text}")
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
        print("📨 NOTIFY_DEBUG: Manager notification created successfully")
        print("📨 NOTIFY_DEBUG: All submission notifications completed!")

    async def _send_approval_notifications(self, request: RegularizationRequest):
        """Send notifications when regularization is approved"""
        print("🎉 APPROVAL_DEBUG: ==================== APPROVAL NOTIFICATION START ====================")
        print(f"🎉 APPROVAL_DEBUG: Sending approval notifications for request {request.id}")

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

        print(f"🎉 APPROVAL_DEBUG: Employee: {employee.first_name} {employee.last_name} ({employee.email})")
        print(f"🎉 APPROVAL_DEBUG: Manager: {manager.first_name} {manager.last_name} ({manager.email})")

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
        print("🎉 APPROVAL_DEBUG: Sending email notification to employee...")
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

            print("🎉 APPROVAL_DEBUG: Template data prepared for approval email:")
            for key, value in template_data.items():
                print(f"🎉 APPROVAL_DEBUG:   {key}: {value}")

            # Send approval email to employee
            email_success = await email_service.send_regularization_approved(
                regularization_request=request,
                employee=employee,
                manager=manager,
                template_data=template_data
            )

            print(f"🎉 APPROVAL_DEBUG: Approval email sent: {email_success}")

        except Exception as e:
            print(f"🎉 APPROVAL_DEBUG: ❌ Failed to send approval email: {str(e)}")
            import traceback
            print(f"🎉 APPROVAL_DEBUG: Full traceback: {traceback.format_exc()}")

        print("🎉 APPROVAL_DEBUG: ==================== APPROVAL NOTIFICATION END ====================")

    async def _send_rejection_notifications(self, request: RegularizationRequest):
        """Send notifications when regularization is rejected"""
        print("❌ REJECTION_DEBUG: ==================== REJECTION NOTIFICATION START ====================")
        print(f"❌ REJECTION_DEBUG: Sending rejection notifications for request {request.id}")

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

        print(f"❌ REJECTION_DEBUG: Employee: {employee.first_name} {employee.last_name} ({employee.email})")
        print(f"❌ REJECTION_DEBUG: Manager: {manager.first_name} {manager.last_name} ({manager.email})")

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
        print("❌ REJECTION_DEBUG: Sending email notification to employee...")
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

            print("❌ REJECTION_DEBUG: Template data prepared for rejection email:")
            for key, value in template_data.items():
                print(f"❌ REJECTION_DEBUG:   {key}: {value}")

            # Send rejection email to employee
            email_success = await email_service.send_regularization_rejected(
                regularization_request=request,
                employee=employee,
                manager=manager,
                template_data=template_data
            )

            print(f"❌ REJECTION_DEBUG: Rejection email sent: {email_success}")

        except Exception as e:
            print(f"❌ REJECTION_DEBUG: ❌ Failed to send rejection email: {str(e)}")
            import traceback
            print(f"❌ REJECTION_DEBUG: Full traceback: {traceback.format_exc()}")

        print("❌ REJECTION_DEBUG: ==================== REJECTION NOTIFICATION END ====================")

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
        # Validate inputs
        manager_id = validate.validate_uuid(manager_id, "Manager ID")
        result = await self.db.execute(
            select(RegularizationRequest)
            .options(selectinload(RegularizationRequest.employee))
            .where(
                and_(
                    RegularizationRequest.approver_id == manager_id,
                    RegularizationRequest.status == RegularizationStatus.PENDING,
                )
            )
            .order_by(desc(RegularizationRequest.created_at))
        )

        return result.scalars().all()

    async def get_all_regularization_requests_for_hr(
        self,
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
        Get all regularization requests with filtering and pagination for HR admin.
        Returns tuple of (requests, total_count).
        """
        from sqlalchemy import func, or_

        # Build base query with joins
        query = (
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.employee),
                selectinload(RegularizationRequest.approver),
            )
        )

        # Build filter conditions
        conditions = []

        # Date filters
        if from_date:
            conditions.append(RegularizationRequest.regularization_date >= from_date)
        if to_date:
            conditions.append(RegularizationRequest.regularization_date <= to_date)

        # Status filter
        if status:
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
        query = query.order_by(desc(RegularizationRequest.created_at))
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

        if request.status != RegularizationStatus.PENDING:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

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
            print(f"📊 QUOTA_INCREMENT: Quota incremented for non-grace period request")
        else:
            if request.reason_code == RegularizationReason.CLIENT_HOLIDAY:
                print(f"📊 QUOTA_INCREMENT: Skipping quota increment for CLIENT_HOLIDAY")
            else:
                print(f"📊 QUOTA_INCREMENT: Skipping quota increment - Grace period active")

        # Try to generate comp-off credit request if applicable (WO/PH shifts)
        await self._try_generate_compoff_for_regularization(
            request.employee_id, request.regularization_date, punch_record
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

        if request.status != RegularizationStatus.PENDING:
            raise RegularizationError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {request_id} is already {request.status.value if hasattr(request.status, 'value') else str(request.status)}",
            )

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
        print("🎉 HR_APPROVAL_DEBUG: ==================== HR APPROVAL NOTIFICATION START ====================")
        print(f"🎉 HR_APPROVAL_DEBUG: Sending HR approval notifications for request {request.id}")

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

        print(f"🎉 HR_APPROVAL_DEBUG: Employee: {employee.first_name} {employee.last_name} ({employee.email})")
        print(f"🎉 HR_APPROVAL_DEBUG: HR User: {hr_user_name} ({hr_user.email})")
        print(f"🎉 HR_APPROVAL_DEBUG: Original Approver: {original_approver.first_name if original_approver else 'None'}")

        # Get all HR managers for email notification
        hr_managers = await self.get_all_hr_managers()
        print(f"🎉 HR_APPROVAL_DEBUG: Found {len(hr_managers)} HR managers to notify")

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
        print("🎉 HR_APPROVAL_DEBUG: Sending email notification to employee...")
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

            print(f"🎉 HR_APPROVAL_DEBUG: CC list: {[e.email for e in cc_employees]}")

            # Send approval email to employee with CC to HR and original approver
            email_success = await email_service.email_service.send_workflow_email(
                template_name="regularization_approved",
                to_employee=employee,
                template_data=template_data,
                cc_employees=cc_employees,
                manager=hr_user,
            )
            print(f"🎉 HR_APPROVAL_DEBUG: Employee email sent: {email_success}")

            # Send notification emails to all HR managers
            print(f"🎉 HR_APPROVAL_DEBUG: Sending notification emails to {len(hr_managers)} HR managers...")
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
                    print(f"🎉 HR_APPROVAL_DEBUG: Notification email sent to HR manager: {hr_manager.email}")
                except Exception as e:
                    print(f"🎉 HR_APPROVAL_DEBUG: Failed to send email to HR manager {hr_manager.email}: {str(e)}")

        except Exception as e:
            print(f"🎉 HR_APPROVAL_DEBUG: ❌ Failed to send approval emails: {str(e)}")
            import traceback
            print(f"🎉 HR_APPROVAL_DEBUG: Full traceback: {traceback.format_exc()}")

        print("🎉 HR_APPROVAL_DEBUG: ==================== HR APPROVAL NOTIFICATION END ====================")

    async def _send_hr_rejection_notifications(self, request: RegularizationRequest, hr_user_id: UUID):
        """Send notifications when regularization is rejected by HR"""
        print("❌ HR_REJECTION_DEBUG: ==================== HR REJECTION NOTIFICATION START ====================")
        print(f"❌ HR_REJECTION_DEBUG: Sending HR rejection notifications for request {request.id}")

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

        print(f"❌ HR_REJECTION_DEBUG: Employee: {employee.first_name} {employee.last_name} ({employee.email})")
        print(f"❌ HR_REJECTION_DEBUG: HR User: {hr_user_name} ({hr_user.email})")
        print(f"❌ HR_REJECTION_DEBUG: Original Approver: {original_approver.first_name if original_approver else 'None'}")

        # Get all HR managers for email notification
        hr_managers = await self.get_all_hr_managers()
        print(f"❌ HR_REJECTION_DEBUG: Found {len(hr_managers)} HR managers to notify")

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
        print("❌ HR_REJECTION_DEBUG: Sending email notification to employee...")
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

            print(f"❌ HR_REJECTION_DEBUG: CC list: {[e.email for e in cc_employees]}")

            # Send rejection email to employee with CC to HR and original approver
            email_success = await email_service.email_service.send_workflow_email(
                template_name="regularization_rejected",
                to_employee=employee,
                template_data=template_data,
                cc_employees=cc_employees,
                manager=hr_user,
            )
            print(f"❌ HR_REJECTION_DEBUG: Employee email sent: {email_success}")

            # Send notification emails to all HR managers
            print(f"❌ HR_REJECTION_DEBUG: Sending notification emails to {len(hr_managers)} HR managers...")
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
                    print(f"❌ HR_REJECTION_DEBUG: Notification email sent to HR manager: {hr_manager.email}")
                except Exception as e:
                    print(f"❌ HR_REJECTION_DEBUG: Failed to send email to HR manager {hr_manager.email}: {str(e)}")

        except Exception as e:
            print(f"❌ HR_REJECTION_DEBUG: ❌ Failed to send rejection emails: {str(e)}")
            import traceback
            print(f"❌ HR_REJECTION_DEBUG: Full traceback: {traceback.format_exc()}")

        print("❌ HR_REJECTION_DEBUG: ==================== HR REJECTION NOTIFICATION END ====================")


# Compatibility function for approval router integration
async def handle_approval_status_change(
    session: AsyncSession,
    approval_request_id: int,
    new_status: ApprovalStatus,
    approver_id: UUID = None,
    decision_reason: str = None,
):
    """
    Handle regularization approval status change.
    Called by the approval router when manager approves/rejects.
    """
    # Validate inputs
    if approver_id:
        approver_id = validate.validate_uuid(approver_id, "Approver ID")

    # Get the regularization request by approval_request_id
    result = await session.execute(
        select(RegularizationRequest).where(
            RegularizationRequest.approval_request_id == approval_request_id
        )
    )

    request = result.scalar_one_or_none()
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
