"""
Shift Date Service - Handles date rollover logic for different shift types

This service provides shift-aware date calculation to fix the critical bug where
night shift punches are recorded on wrong dates due to midnight rollover.

Key Concepts:
- Regular shifts: Rollover at midnight (12:00 AM)
- Night shifts: Rollover at noon (12:00 PM)
- Shift date is based on shift start date, not actual punch time
"""

from datetime import date, datetime, time, timedelta
from typing import Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.roster import RosterEntry
from src.models.shift import EmployeeShiftMapping, Shift


class ShiftDateService:
    """Service to handle shift-aware date calculations"""

    # Rollover times
    REGULAR_SHIFT_ROLLOVER = time(0, 0)  # Midnight - 12:00 AM
    NIGHT_SHIFT_ROLLOVER = time(12, 0)  # Noon - 12:00 PM
    PH_WO_SHIFT_ROLLOVER = time(7, 0)  # 7:00 AM - Special rollover for PH/WO shifts

    # Non-working day shift codes that need special rollover
    NON_WORKING_SHIFT_CODES = ["PH", "WO", "Public Holiday"]

    @classmethod
    def _is_ph_wo_shift(cls, shift: Optional[Shift]) -> bool:
        """Check if shift is a PH or WO shift that needs special rollover logic"""
        if not shift:
            return False
        return (shift.code in cls.NON_WORKING_SHIFT_CODES or
                shift.name in cls.NON_WORKING_SHIFT_CODES)

    @classmethod
    def calculate_shift_date(
        cls,
        punch_time: datetime,
        shift: Optional[Shift] = None,
        employee_timezone: Optional[str] = None,
    ) -> date:
        """
        Calculate the correct shift date based on punch time and shift type in employee's timezone.

        Args:
            punch_time: The actual time when punch occurred (UTC)
            shift: The shift object (if available)
            employee_timezone: Employee's timezone (e.g., 'Asia/Kolkata')

        Returns:
            The correct date for the shift (not necessarily punch date)
        """
        # Convert UTC punch time to employee's timezone if provided
        if employee_timezone:
            try:
                import pytz

                tz = pytz.timezone(employee_timezone)
                local_punch_time = punch_time.astimezone(tz)
                current_date = local_punch_time.date()
                current_time = local_punch_time.time()
                print(
                    f"🌍 Timezone-aware calculation: UTC {punch_time} -> {employee_timezone} {local_punch_time}"
                )
            except Exception as e:
                print(f"⚠️ Timezone conversion failed: {e}, using UTC")
                current_date = punch_time.date()
                current_time = punch_time.time()
        else:
            current_date = punch_time.date()
            current_time = punch_time.time()

        # If no shift provided, assume regular shift
        if not shift:
            return current_date

        # Special handling for PH/WO shifts - rollover at 7:00 AM
        if cls._is_ph_wo_shift(shift):
            # PH/WO shift rollover at 7:00 AM in employee's timezone
            if current_time < cls.PH_WO_SHIFT_ROLLOVER:
                # It's before 7:00 AM, so this punch belongs to previous day's PH/WO shift
                return current_date - timedelta(days=1)
            else:
                # It's after 7:00 AM, so this punch belongs to today's PH/WO shift
                return current_date

        # For night shifts (overnight shifts)
        elif shift.is_overnight:
            # Overnight shifts rollover at noon (12:00 PM)
            # This gives grace period for late punch-outs
            if current_time < cls.NIGHT_SHIFT_ROLLOVER:
                # Before noon → belongs to previous day's overnight shift
                return current_date - timedelta(days=1)
            elif current_time >= shift.start_time:
                # After shift start time (e.g., 9 PM) → belongs to today's overnight shift
                return current_date
            else:
                # Between noon and shift start (gap period)
                # Show today's upcoming shift
                return current_date
        else:
            # Regular shift rollover at midnight (12:00 AM)
            # For regular shifts, punch date is simply the current date
            return current_date

    @classmethod
    async def get_shift_date_for_employee_with_local_time(
        cls, employee_id: UUID, local_time: datetime, timezone_name: str, session: AsyncSession
    ) -> Tuple[date, Optional[Shift], Optional[UUID]]:
        """
        Get the correct shift date using client-provided local time and timezone.
        This is the preferred method as it avoids timezone conversion issues.

        Args:
            employee_id: Employee UUID
            local_time: Client's local time (without timezone info)
            timezone_name: Client's timezone name (e.g., 'Asia/Kolkata')
            session: Database session

        Returns:
            Tuple of (shift_date, shift_object, shift_mapping_id)
        """
        print(f"🌍 Using client-provided timezone: {timezone_name}")
        print(f"🌍 Client local time: {local_time}")

        # Use local time directly for date calculation
        local_date = local_time.date()
        local_time_only = local_time.time()

        # Step 1: Check both current date and previous date for roster entries
        # Enhanced logic to handle different rollover times
        potential_dates = []

        if local_time_only < cls.PH_WO_SHIFT_ROLLOVER:
            # Before 7:00 AM - check previous day's PH/WO shifts FIRST, then night shifts
            potential_dates.append(local_date - timedelta(days=1))
            potential_dates.append(local_date)
        elif local_time_only < cls.NIGHT_SHIFT_ROLLOVER:
            # Between 7:00 AM and noon
            # CRITICAL FIX: Only check previous day if we are arguably within the buffer of a night shift.
            # However, since we can't check the specific shift's buffer without loading it,
            # we will check both but rely on STRICT VALIDATION in the loop below to reject
            # previous day if it's too late.
            potential_dates.append(local_date - timedelta(days=1))
            potential_dates.append(local_date)
        else:
            # After noon - prioritize current day's shift
            potential_dates.append(local_date)

        print(f"🔍 Checking potential dates for roster: {potential_dates}")

        # Step 2: Look for roster entries and calculate correct shift date for each
        for check_date in potential_dates:
            roster_data = await cls._get_roster_shift(employee_id, check_date, session)
            if roster_data:
                roster_entry, shift = roster_data
                print(f"📅 Found roster entry for {check_date}: {roster_entry.shift_code}")

                if shift:
                    # Calculate the correct shift date using the actual shift object
                    calculated_shift_date = cls._calculate_shift_date_from_local_time(
                        local_time, shift
                    )
                    print(f"🧮 Calculated shift date for {shift.name} shift: {calculated_shift_date}")

                    # SPECIAL LOGIC FOR PH/WO SHIFTS: Only extend past midnight if user has punched in
                    if cls._is_ph_wo_shift(shift) and calculated_shift_date == check_date:
                        # Check if this is after midnight but before 7 AM AND if it's a previous day's PH/WO
                        if local_time_only < cls.PH_WO_SHIFT_ROLLOVER and check_date < local_date:
                            # Check if user has punched in on the previous day's PH/WO shift
                            has_punched_in = await cls._check_punch_in_exists(
                                employee_id, check_date, session
                            )
                            print(f"🔍 PH/WO rollover check: Time={local_time_only}, Date={check_date}, Has punch-in={has_punched_in}")

                            if not has_punched_in:
                                # User has NOT punched in on PH/WO, skip this shift and check next date
                                print(f"⏭️  SKIP: No punch-in on {check_date} PH/WO, checking current day's shift")
                                continue

                    # FIXED: Only return if the calculated shift date matches the roster date
                    # This ensures we respect the rollover logic
                    if calculated_shift_date == check_date:
                        # CRITICAL FIX: Check if we are past the allowed buffer for this shift (Original Shift Logic)
                        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time
                        
                        # Buffer calculation (approximate for date selection)
                        EXTENDED_BUFFER_HOURS = 4
                        buffer_minutes = EXTENDED_BUFFER_HOURS * 60
                        
                        from src.services.shift_validation_service import ShiftValidationService
                        shift_end_dt = ShiftValidationService.get_shift_end_datetime(check_date, shift)
                        buffer_deadline_dt = shift_end_dt + timedelta(minutes=buffer_minutes)
                        
                        # Ensure timezone awareness matches
                        if local_time.tzinfo and buffer_deadline_dt.tzinfo is None:
                             from datetime import timezone as tz
                             buffer_deadline_dt = buffer_deadline_dt.replace(tzinfo=tz.utc) 
                             if local_time.tzinfo:
                                  buffer_deadline_dt = buffer_deadline_dt.replace(tzinfo=local_time.tzinfo)
                        
                        if local_time > buffer_deadline_dt:
                             print(f"⏭️ SKIP: {check_date} shift {shift.name} ended at {shift_end_dt} + buffer <= {buffer_deadline_dt}. Current {local_time} is too late.")
                             continue
                             
                        print(f"✅ MATCH: Found correct shift for date {check_date}: {shift.name}")
                        return calculated_shift_date, shift, None
                    else:
                        print(f"❌ NO MATCH: Calculated date {calculated_shift_date} != roster date {check_date}")
                else:
                    # Create basic shift from roster code for calculation
                    basic_shift = cls._create_basic_shift_from_code(roster_entry.shift_code)
                    calculated_shift_date = cls._calculate_shift_date_from_local_time(
                        local_time, basic_shift
                    )
                    print(f"🧮 Calculated shift date for {roster_entry.shift_code} shift: {calculated_shift_date}")

                    # SPECIAL LOGIC FOR PH/WO SHIFTS: Only extend past midnight if user has punched in
                    if cls._is_ph_wo_shift(basic_shift) and calculated_shift_date == check_date:
                        # Check if this is after midnight but before 7 AM AND if it's a previous day's PH/WO
                        if local_time_only < cls.PH_WO_SHIFT_ROLLOVER and check_date < local_date:
                            # Check if user has punched in on the previous day's PH/WO shift
                            has_punched_in = await cls._check_punch_in_exists(
                                employee_id, check_date, session
                            )
                            print(f"🔍 PH/WO rollover check: Time={local_time_only}, Date={check_date}, Has punch-in={has_punched_in}")

                            if not has_punched_in:
                                # User has NOT punched in on PH/WO, skip this shift and check next date
                                print(f"⏭️  SKIP: No punch-in on {check_date} PH/WO, checking current day's shift")
                                continue

                    # FIXED: Only return if the calculated shift date matches the roster date
                    if calculated_shift_date == check_date:
                        # CRITICAL FIX: Check if we are past the allowed buffer for this shift (Original Shift Logic)
                        shift_end = basic_shift.end_time if basic_shift.end_time else basic_shift.calculated_end_time
                        
                        # Buffer calculation (approximate for date selection)
                        EXTENDED_BUFFER_HOURS = 4
                        buffer_minutes = EXTENDED_BUFFER_HOURS * 60
                        
                        from src.services.shift_validation_service import ShiftValidationService
                        shift_end_dt = ShiftValidationService.get_shift_end_datetime(check_date, basic_shift)
                        buffer_deadline_dt = shift_end_dt + timedelta(minutes=buffer_minutes)
                        
                        # Ensure timezone awareness matches
                        if local_time.tzinfo and buffer_deadline_dt.tzinfo is None:
                             from datetime import timezone as tz
                             buffer_deadline_dt = buffer_deadline_dt.replace(tzinfo=tz.utc) 
                             if local_time.tzinfo:
                                  buffer_deadline_dt = buffer_deadline_dt.replace(tzinfo=local_time.tzinfo)
                        
                        if local_time > buffer_deadline_dt:
                             print(f"⏭️ SKIP: {check_date} shift {basic_shift.name} ended at {shift_end_dt} + buffer <= {buffer_deadline_dt}. Current {local_time} is too late.")
                             continue
                             
                        print(f"✅ MATCH: Found correct roster shift for date {check_date}: {roster_entry.shift_code}")
                        return calculated_shift_date, basic_shift, None
                    else:
                        print(f"❌ NO MATCH: Calculated date {calculated_shift_date} != roster date {check_date}")

        # No roster data found = No schedule for this employee on this date
        # Return local date as fallback
        print(f"⚠️ No roster found, using local date: {local_date}")
        return local_date, None, None

    @classmethod
    def _calculate_shift_date_from_local_time(
        cls,
        local_time: datetime,
        shift: Optional[Shift] = None,
    ) -> date:
        """
        Calculate the correct shift date from local time (no timezone conversion needed).

        Args:
            local_time: The local time when punch occurred
            shift: The shift object (if available)

        Returns:
            The correct date for the shift
        """
        current_date = local_time.date()
        current_time = local_time.time()

        # If no shift provided, assume regular shift
        if not shift:
            return current_date

        # Special handling for PH/WO shifts - rollover at 7:00 AM
        if cls._is_ph_wo_shift(shift):
            # PH/WO shift rollover at 7:00 AM
            if current_time < cls.PH_WO_SHIFT_ROLLOVER:
                # It's before 7:00 AM, so this punch belongs to previous day's PH/WO shift
                return current_date - timedelta(days=1)
            else:
                # It's after 7:00 AM, so this punch belongs to today's PH/WO shift
                return current_date

        # For night shifts (overnight shifts)
        elif shift.is_overnight:
            # Overnight shifts rollover at noon (12:00 PM)
            # This gives grace period for late punch-outs
            if current_time < cls.NIGHT_SHIFT_ROLLOVER:
                # Before noon → belongs to previous day's overnight shift
                return current_date - timedelta(days=1)
            elif current_time >= shift.start_time:
                # After shift start time (e.g., 9 PM) → belongs to today's overnight shift
                return current_date
            else:
                # Between noon and shift start (gap period)
                # Show today's upcoming shift
                return current_date
        else:
            # Regular shift rollover at midnight (12:00 AM)
            # For regular shifts, punch date is simply the current date
            return current_date

    @classmethod
    async def get_shift_date_for_employee(
        cls, employee_id: UUID, punch_time: datetime, session: AsyncSession, client_timezone: Optional[str] = "SKIP_DB_LOOKUP"
    ) -> Tuple[date, Optional[Shift], Optional[UUID]]:
        """
        Get the correct shift date for an employee's punch with timezone awareness.

        Args:
            employee_id: Employee UUID
            punch_time: When the punch occurred (UTC)
            session: Database session
            client_timezone: Client-provided timezone (takes priority over DB lookup)

        Returns:
            Tuple of (shift_date, shift_object, shift_mapping_id)
        """
        # Always use client-provided timezone as primary source for global deployment
        employee_timezone = client_timezone
        if not employee_timezone or employee_timezone == "SKIP_DB_LOOKUP":
            # Fallback to UTC if no client timezone provided
            print(f"⚠️ No client timezone provided for employee {employee_id}, using UTC")
            employee_timezone = "UTC"

        # ROSTER IS THE ONLY SOURCE OF TRUTH - Check roster first and only
        # Convert UTC time to employee's local time to get correct date
        if employee_timezone:
            try:
                import pytz

                tz = pytz.timezone(employee_timezone)
                # Ensure punch_time is timezone-aware (UTC)
                if punch_time.tzinfo is None:
                    utc_punch_time = pytz.UTC.localize(punch_time)
                else:
                    utc_punch_time = punch_time
                local_punch_time = utc_punch_time.astimezone(tz)
                local_date = local_punch_time.date()
                local_time = local_punch_time.time()
                print(f"🌍 Using employee timezone: {employee_timezone}")
                print(
                    f"🌍 Timezone-aware calculation: UTC {utc_punch_time} -> {employee_timezone} {local_punch_time}"
                )
            except Exception as e:
                local_punch_time = punch_time
                local_date = punch_time.date()
                local_time = punch_time.time()
                print("⚠️ Timezone conversion failed, using UTC")
        else:
            local_punch_time = punch_time
            local_date = punch_time.date()
            local_time = punch_time.time()

        # Enhanced logic to handle different rollover times (PH/WO: 7AM, Night: 12PM, Regular: 12AM)
        potential_dates = []

        if local_time < cls.PH_WO_SHIFT_ROLLOVER:
            # Before 7:00 AM - check previous day's PH/WO shifts FIRST, then night shifts
            potential_dates.append(local_date - timedelta(days=1))
            potential_dates.append(local_date)
        elif local_time < cls.NIGHT_SHIFT_ROLLOVER:
            # Between 7:00 AM and noon - prioritize previous day's night shift, current day's PH/WO
            potential_dates.append(local_date - timedelta(days=1))
            potential_dates.append(local_date)
        else:
            # After noon - prioritize current day's shift
            potential_dates.append(local_date)

        print(f"🔍 Checking potential dates for roster: {potential_dates}")

        for check_date in potential_dates:
            roster_data = await cls._get_roster_shift(employee_id, check_date, session)
            if roster_data:
                roster_entry, shift = roster_data
                print(f"📅 Found roster entry for {check_date}: {roster_entry.shift_code}")

                if shift:
                    calculated_shift_date = cls.calculate_shift_date(
                        local_punch_time if employee_timezone else punch_time,
                        shift,
                        employee_timezone,
                    )
                    print(f"🧮 Calculated shift date for {shift.name} shift: {calculated_shift_date}")

                    # SPECIAL LOGIC FOR PH/WO SHIFTS: Only extend past midnight if user has punched in
                    if cls._is_ph_wo_shift(shift) and calculated_shift_date == check_date:
                        # Check if this is after midnight but before 7 AM AND if it's a previous day's PH/WO
                        if local_time < cls.PH_WO_SHIFT_ROLLOVER and check_date < local_date:
                            # Check if user has punched in on the previous day's PH/WO shift
                            has_punched_in = await cls._check_punch_in_exists(
                                employee_id, check_date, session
                            )
                            print(f"🔍 PH/WO rollover check: Time={local_time}, Date={check_date}, Has punch-in={has_punched_in}")

                            if not has_punched_in:
                                # User has NOT punched in on PH/WO, skip this shift and check next date
                                print(f"⏭️  SKIP: No punch-in on {check_date} PH/WO, checking current day's shift")
                                continue

                    # FIXED: Only return if the calculated shift date matches the roster date
                    # This ensures we respect the rollover logic
                    if calculated_shift_date == check_date:
                        print(f"✅ MATCH: Found correct shift for date {check_date}: {shift.name}")
                        return calculated_shift_date, shift, None
                    else:
                        print(f"❌ NO MATCH: Calculated date {calculated_shift_date} != roster date {check_date}")
                else:
                    # Create basic shift from roster code
                    basic_shift = cls._create_basic_shift_from_code(roster_entry.shift_code)
                    calculated_shift_date = cls.calculate_shift_date(
                        local_punch_time if employee_timezone else punch_time,
                        basic_shift,
                        employee_timezone,
                    )
                    print(f"🧮 Calculated shift date for {roster_entry.shift_code} shift: {calculated_shift_date}")

                    # SPECIAL LOGIC FOR PH/WO SHIFTS: Only extend past midnight if user has punched in
                    if cls._is_ph_wo_shift(basic_shift) and calculated_shift_date == check_date:
                        # Check if this is after midnight but before 7 AM AND if it's a previous day's PH/WO
                        if local_time < cls.PH_WO_SHIFT_ROLLOVER and check_date < local_date:
                            # Check if user has punched in on the previous day's PH/WO shift
                            has_punched_in = await cls._check_punch_in_exists(
                                employee_id, check_date, session
                            )
                            print(f"🔍 PH/WO rollover check: Time={local_time}, Date={check_date}, Has punch-in={has_punched_in}")

                            if not has_punched_in:
                                # User has NOT punched in on PH/WO, skip this shift and check next date
                                print(f"⏭️  SKIP: No punch-in on {check_date} PH/WO, checking current day's shift")
                                continue

                    # FIXED: Only return if the calculated shift date matches the roster date
                    if calculated_shift_date == check_date:
                        print(f"✅ MATCH: Found correct roster shift for date {check_date}: {roster_entry.shift_code}")
                        return calculated_shift_date, basic_shift, None
                    else:
                        print(f"❌ NO MATCH: Calculated date {calculated_shift_date} != roster date {check_date}")

        # No roster data found = No schedule for this employee on this date
        # Return None for shift to indicate no schedule
        return (
            cls.calculate_shift_date(
                local_punch_time if employee_timezone else punch_time, None, employee_timezone
            ),
            None,
            None,
        )

    @classmethod
    async def _check_punch_in_exists(
        cls, employee_id: UUID, shift_date: date, session: AsyncSession
    ) -> bool:
        """
        Check if employee has punched in on a specific shift date.
        Used to determine if PH/WO shift should extend past midnight.
        """
        try:
            from src.models.punch import PunchRecord

            query = (
                select(PunchRecord)
                .where(
                    and_(
                        PunchRecord.employee_id == employee_id,
                        PunchRecord.date == shift_date,
                        PunchRecord.punch_in.isnot(None),
                    )
                )
            )

            result = await session.execute(query)
            punch_record = result.first()
            print(f"🔍 Punch-in check result for {shift_date}: {punch_record is not None}")
            return punch_record is not None
        except Exception as e:
            print(f"⚠️ Error checking punch-in existence: {e}")
            return False

    @classmethod
    async def _get_employee_shift_mapping(
        cls, employee_id: UUID, target_date: date, session: AsyncSession
    ) -> Optional[Tuple[EmployeeShiftMapping, Shift]]:
        """Get current shift mapping for employee"""
        try:
            query = (
                select(EmployeeShiftMapping, Shift)
                .join(Shift, EmployeeShiftMapping.shift_id == Shift.id)
                .where(
                    and_(
                        EmployeeShiftMapping.employee_id == employee_id,
                        EmployeeShiftMapping.is_active is True,
                        EmployeeShiftMapping.effective_from <= target_date,
                        (EmployeeShiftMapping.effective_to.is_(None))
                        | (EmployeeShiftMapping.effective_to >= target_date),
                    )
                )
                .order_by(desc(EmployeeShiftMapping.effective_from))
            )

            result = await session.execute(query)
            return result.first()
        except Exception:
            return None

    @classmethod
    async def _get_roster_shift(
        cls, employee_id: UUID, target_date: date, session: AsyncSession
    ) -> Optional[Tuple[RosterEntry, Optional[Shift]]]:
        """Get shift from roster entry"""
        try:
            query = (
                select(RosterEntry, Shift)
                .join(Shift, RosterEntry.shift_id == Shift.id, isouter=True)
                .where(
                    and_(
                        RosterEntry.employee_id == employee_id,
                        RosterEntry.roster_date == target_date,
                        RosterEntry.is_processed == True,
                    )
                )
                .order_by(desc(RosterEntry.created_at))
            )

            result = await session.execute(query)
            return result.first()
        except Exception:
            return None

    @classmethod
    def _create_basic_shift_from_code(cls, shift_code: str) -> Shift:
        """Create basic shift object from shift code for date calculation"""
        # Default shift definitions
        shift_definitions = {
            "Morning": {"start_time": time(9, 0), "duration": 8.0, "is_overnight": False},
            "Afternoon": {"start_time": time(13, 0), "duration": 8.0, "is_overnight": False},
            "Evening": {"start_time": time(17, 0), "duration": 8.0, "is_overnight": True},
            "Night": {"start_time": time(21, 0), "duration": 10.0, "is_overnight": True},
            "General": {"start_time": time(9, 0), "duration": 8.0, "is_overnight": False},
            "PH": {"start_time": time(0, 0), "duration": 24.0, "is_overnight": False},  # PH shift - special rollover
            "WO": {"start_time": time(0, 0), "duration": 24.0, "is_overnight": False},  # WO shift - special rollover
            "Public Holiday": {"start_time": time(0, 0), "duration": 24.0, "is_overnight": False},  # PH shift - special rollover
        }

        definition = shift_definitions.get(shift_code, shift_definitions["General"])

        # Create a basic shift object (not saved to DB)
        basic_shift = Shift(
            name=f"{shift_code} Shift",
            code=shift_code,
            start_time=definition["start_time"],
            duration_hours=definition["duration"],
            is_overnight=definition["is_overnight"],
            shift_type="NIGHT" if definition["is_overnight"] else "REGULAR",
        )

        return basic_shift

    @classmethod
    def is_valid_punch_time_for_shift_date(
        cls, punch_time: datetime, shift_date: date, shift: Optional[Shift] = None
    ) -> bool:
        """
        Validate if a punch time is valid for a given shift date.

        This helps prevent incorrect punch records and validates the shift date calculation.
        """
        calculated_shift_date = cls.calculate_shift_date(punch_time, shift)
        return calculated_shift_date == shift_date

    @classmethod
    def get_shift_date_range(
        cls, shift_date: date, shift: Optional[Shift] = None
    ) -> Tuple[datetime, datetime]:
        """
        Get the datetime range for a shift date.

        Args:
            shift_date: The shift date
            shift: The shift object

        Returns:
            Tuple of (shift_start_datetime, shift_end_datetime)
        """
        if not shift:
            # Regular day shift
            start_datetime = datetime.combine(shift_date, time(0, 0))
            end_datetime = datetime.combine(shift_date + timedelta(days=1), time(0, 0))
            return start_datetime, end_datetime

        if cls._is_ph_wo_shift(shift):
            # PH/WO shift: rollover is at 7:00 AM, so valid range is from 7:00 AM of shift_date to 7:00 AM of next day
            start_datetime = datetime.combine(shift_date, cls.PH_WO_SHIFT_ROLLOVER)
            end_datetime = datetime.combine(
                shift_date + timedelta(days=1), cls.PH_WO_SHIFT_ROLLOVER
            )
            return start_datetime, end_datetime
        elif shift.is_overnight:
            # Night shift: starts on shift_date evening, ends next day morning
            # But rollover is at noon, so valid range is from noon of shift_date to noon of next day
            start_datetime = datetime.combine(shift_date, cls.NIGHT_SHIFT_ROLLOVER)
            end_datetime = datetime.combine(
                shift_date + timedelta(days=1), cls.NIGHT_SHIFT_ROLLOVER
            )
            return start_datetime, end_datetime
        else:
            # Regular shift: from midnight to midnight
            start_datetime = datetime.combine(shift_date, time(0, 0))
            end_datetime = datetime.combine(shift_date + timedelta(days=1), time(0, 0))
            return start_datetime, end_datetime

    @classmethod
    def explain_shift_date_calculation(
        cls, punch_time: datetime, shift: Optional[Shift] = None
    ) -> dict:
        """
        Provide detailed explanation of how shift date was calculated.
        Useful for debugging and audit purposes.
        """
        shift_date = cls.calculate_shift_date(punch_time, shift)
        punch_date = punch_time.date()

        # Determine shift type and rollover logic
        if shift and cls._is_ph_wo_shift(shift):
            shift_type = "ph_wo"
            rollover_time = cls.PH_WO_SHIFT_ROLLOVER.strftime("%H:%M")
        elif shift and shift.is_overnight:
            shift_type = "night"
            rollover_time = cls.NIGHT_SHIFT_ROLLOVER.strftime("%H:%M")
        else:
            shift_type = "regular"
            rollover_time = cls.REGULAR_SHIFT_ROLLOVER.strftime("%H:%M")

        explanation = {
            "punch_time": punch_time.isoformat(),
            "punch_date": punch_date.isoformat(),
            "calculated_shift_date": shift_date.isoformat(),
            "shift_type": shift_type,
            "rollover_time": rollover_time,
            "date_adjusted": shift_date != punch_date,
            "explanation": "",
        }

        # Generate explanation based on shift type
        if shift and cls._is_ph_wo_shift(shift):
            if punch_time.time() < cls.PH_WO_SHIFT_ROLLOVER:
                explanation["explanation"] = (
                    f"PH/WO shift punch before {cls.PH_WO_SHIFT_ROLLOVER.strftime('%H:%M')} belongs to previous day's shift"
                )
            else:
                explanation["explanation"] = (
                    f"PH/WO shift punch after {cls.PH_WO_SHIFT_ROLLOVER.strftime('%H:%M')} belongs to today's shift"
                )
        elif shift and shift.is_overnight:
            if punch_time.time() < cls.NIGHT_SHIFT_ROLLOVER:
                explanation["explanation"] = (
                    f"Night shift punch before {cls.NIGHT_SHIFT_ROLLOVER.strftime('%H:%M')} belongs to previous day's shift"
                )
            else:
                explanation["explanation"] = (
                    f"Night shift punch after {cls.NIGHT_SHIFT_ROLLOVER.strftime('%H:%M')} belongs to today's shift"
                )
        else:
            explanation["explanation"] = "Regular shift uses same date as punch date"

        return explanation

    @classmethod
    async def _get_employee_timezone(
        cls, employee_id: UUID, session: AsyncSession
    ) -> Optional[str]:
        """Get employee's timezone preference"""
        try:
            from src.models.employee import Employee
            from src.models.location import Location

            query = (
                select(Employee, Location)
                .join(Location, Employee.base_location_id == Location.id, isouter=True)
                .where(Employee.id == employee_id)
            )

            result = await session.execute(query)
            employee_data = result.first()

            if not employee_data:
                return None

            employee, location = employee_data

            # Priority 1: Employee's personal timezone preference
            if hasattr(employee, "timezone") and employee.timezone:
                print(f"🌍 Using employee timezone: {employee.timezone}")
                return employee.timezone

            # Priority 2: Location's timezone
            if location and hasattr(location, "timezone") and location.timezone:
                print(f"🌍 Using location timezone: {location.timezone}")
                return location.timezone

            # Priority 3: Default based on location country
            if location and location.country:
                country_timezone = cls._get_country_default_timezone(location.country)
                if country_timezone:
                    print(f"🌍 Using country default timezone: {country_timezone}")
                    return country_timezone

            print("🌍 No timezone found, using UTC")
            return None

        except Exception as e:
            print(f"⚠️ Error getting employee timezone: {e}")
            return None

    @classmethod
    def _get_country_default_timezone(cls, country: str) -> Optional[str]:
        """Get default timezone for a country"""
        country_timezones = {
            "India": "Asia/Kolkata",
            "United States": "America/New_York",
            "United Kingdom": "Europe/London",
            "Germany": "Europe/Berlin",
            "Japan": "Asia/Tokyo",
            "Australia": "Australia/Sydney",
            "China": "Asia/Shanghai",
            "Singapore": "Asia/Singapore",
            "UAE": "Asia/Dubai",
        }
        return country_timezones.get(country)
