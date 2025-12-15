"""
Shift-based punch validation service with grace periods

This service handles:
- Punch validation for different shift types
- 30-minute grace periods for specific shifts
- Special handling for General Shift (no clause punching restrictions)
- Overnight shift handling
"""

from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Optional, Tuple

from src.models.shift import Shift


class ShiftValidationResult(Enum):
    """Validation result codes"""

    VALID = "VALID"
    TOO_EARLY = "TOO_EARLY"
    TOO_LATE = "TOO_LATE"
    GENERAL_SHIFT_ALLOWED = "GENERAL_SHIFT_ALLOWED"
    NON_WORKING_DAY_ALLOWED = "NON_WORKING_DAY_ALLOWED"


class ShiftValidationService:
    """Service for validating punch times against shift schedules"""

    # Grace period in minutes for different shift types
    GRACE_PERIOD_MINUTES = 30  # Normal grace period (no warning)
    EXTENDED_BUFFER_HOURS = 10  # Maximum allowed delay for punch out (with warning)

    # Shift types that require grace period validation
    GRACE_PERIOD_SHIFTS = ["Morning", "Afternoon", "Evening", "Night"]

    # Shift type that allows punching anytime (no restrictions)
    GENERAL_SHIFT = "General"

    # Special shift codes that should not allow punching
    NON_WORK_SHIFTS = ["WO", "Holiday", "Comp OFF", "PH", "Public Holiday"]

    @classmethod
    def validate_punch_in(
        cls, shift: Shift, punch_time: datetime, shift_date: date
    ) -> Tuple[ShiftValidationResult, str, Optional[datetime], Optional[datetime]]:
        """
        Validate punch in time against shift schedule

        Args:
            shift: The shift object
            punch_time: The actual punch in time
            shift_date: The date for which the shift is scheduled

        Returns:
            Tuple of (validation_result, message, allowed_start_time, allowed_end_time)
        """
        if not shift or not shift.start_time:
            return ShiftValidationResult.VALID, "No shift constraints", None, None

        # Check for non-work shifts (WO, Holiday, Comp OFF) - allow but with warning
        if shift.code in cls.NON_WORK_SHIFTS or shift.name in cls.NON_WORK_SHIFTS:
            return (
                ShiftValidationResult.NON_WORKING_DAY_ALLOWED,
                f"Working on {shift.code} (non-working day). Comp-off credits: 4-8 hours = 0.5 credit, 8+ hours = 1.0 credit.",
                None,
                None,
            )

        # General shift has no time restrictions
        if shift.code == cls.GENERAL_SHIFT or shift.name == cls.GENERAL_SHIFT:
            return (
                ShiftValidationResult.GENERAL_SHIFT_ALLOWED,
                "General shift allows punch in at any time",
                None,
                None,
            )

        # Get shift boundaries with grace period
        allowed_start, allowed_end = cls._calculate_punch_in_window(shift, shift_date)

        # Extract time component for comparison
        punch_time_only = punch_time.time()

        # Handle overnight shifts
        if shift.is_overnight or shift.spans_midnight:
            return cls._validate_overnight_punch_in(
                punch_time_only, allowed_start, allowed_end, shift
            )
        else:
            return cls._validate_regular_punch_in(
                punch_time_only, allowed_start, allowed_end, shift
            )

    @classmethod
    def validate_punch_out(
        cls,
        shift: Shift,
        punch_time: datetime,
        shift_date: date,
        punch_in_time: Optional[datetime] = None,
    ) -> Tuple[ShiftValidationResult, str, Optional[datetime], Optional[datetime]]:
        """
        Validate punch out time against shift schedule

        Args:
            shift: The shift object
            punch_time: The actual punch out time
            shift_date: The date for which the shift is scheduled
            punch_in_time: The punch in time (for calculating minimum work duration)

        Returns:
            Tuple of (validation_result, message, allowed_start_time, allowed_end_time)
        """
        if not shift or not shift.start_time:
            return ShiftValidationResult.VALID, "No shift constraints", None, None

        # Check for non-work shifts (WO, Holiday, Comp OFF) - allow but with warning
        if shift.code in cls.NON_WORK_SHIFTS or shift.name in cls.NON_WORK_SHIFTS:
            return (
                ShiftValidationResult.NON_WORKING_DAY_ALLOWED,
                f"Working on {shift.code} (non-working day). Comp-off credits: 4-8 hours = 0.5 credit, 8+ hours = 1.0 credit.",
                None,
                None,
            )

        # General shift has no time restrictions
        if shift.code == cls.GENERAL_SHIFT or shift.name == cls.GENERAL_SHIFT:
            return (
                ShiftValidationResult.GENERAL_SHIFT_ALLOWED,
                "General shift allows punch out at any time",
                None,
                None,
            )

        # Get shift boundaries with grace period
        allowed_start, allowed_end = cls._calculate_punch_out_window(shift, shift_date)

        # Validate using unified datetime logic
        # This handles both regular shifts and cases where buffer spans midnight
        return cls._validate_punch_out_with_datetime(
            punch_time, allowed_start, allowed_end, shift, shift_date
        )

    @classmethod
    def _calculate_punch_in_window(cls, shift: Shift, shift_date: date) -> Tuple[time, time]:
        """Calculate allowed punch in window with grace period"""
        shift_start = shift.start_time

        # Apply 30-minute grace period before shift start
        grace_start = cls._subtract_minutes_from_time(shift_start, cls.GRACE_PERIOD_MINUTES)

        # Allow punch in up to 90 min after shift start (for late arrivals)
        grace_end = cls._add_minutes_to_time(shift_start, 90)

        return grace_start, grace_end

    @classmethod
    def _calculate_punch_out_window(cls, shift: Shift, shift_date: date) -> Tuple[time, time]:
        """
        Calculate allowed punch out window

        User can punch out ANYTIME after punch-in, up to 4 hours after shift ends.
        No minimum work time restriction - just enforce the 4-hour buffer deadline.
        """
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time

        # No minimum time - user can punch out immediately after punch-in
        # Return a very early time as window_start (effectively no lower bound)
        # UPDATE: User request - Show window start as Shift End Time for UI clarity
        # This implies checking out before Shift End is "Early Out" (which is true)
        window_start = shift_end
        
        # Punch out window ends 4 hours after shift end (this is the only hard limit)
        buffer_minutes = cls.EXTENDED_BUFFER_HOURS * 60
        window_end = cls._add_minutes_to_time(shift_end, buffer_minutes)
        
        return window_start, window_end

    @classmethod
    def _validate_regular_punch_in(
        cls, punch_time: time, allowed_start: time, allowed_end: time, shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """Validate punch in for regular (non-overnight) shifts"""

        if punch_time < allowed_start:
            return (
                ShiftValidationResult.TOO_EARLY,
                f"Cannot punch in before {allowed_start.strftime('%H:%M')}. "
                f"Shift starts at {shift.start_time.strftime('%H:%M')} "
                f"(30-minute grace period applied).",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end),
            )
        elif punch_time > allowed_end:
            return (
                ShiftValidationResult.TOO_LATE,
                f"Cannot punch in after {allowed_end.strftime('%H:%M')}. "
                f"Shift started at {shift.start_time.strftime('%H:%M')} "
                f"(2-hour late arrival window exceeded).",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end),
            )
        else:
            return (
                ShiftValidationResult.VALID,
                f"Punch in allowed within shift hours ({shift.start_time.strftime('%H:%M')} - {shift.calculated_end_time.strftime('%H:%M')})",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end),
            )

    @classmethod
    def _validate_regular_punch_out(
        cls, punch_time: time, allowed_start: time, allowed_end: time, shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """
        Validate punch out for regular (non-overnight) shifts

        User can punch out ANYTIME, but only up to 4 hours after shift ends.

        IMPORTANT: Handles midnight rollover when buffer extends past midnight.
        Example: Shift ends 21:00, buffer until 01:00 next day.
        """
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time

        # FIXED: Detect if allowed_end rolled over to next day (midnight crossing)
        # This happens when shift ends late (e.g., 21:00 + 4h = 01:00 next day)
        buffer_crosses_midnight = shift_end > allowed_end

        # DEBUG LOGGING
        print(f"🐛 PUNCH OUT VALIDATION DEBUG:")
        print(f"   Punch time: {punch_time}")
        print(f"   Shift end: {shift_end}")
        print(f"   Allowed end (with buffer): {allowed_end}")
        print(f"   Buffer crosses midnight: {buffer_crosses_midnight}")

        # Only check the upper bound (4-hour buffer deadline)
        # No lower bound - user can punch out anytime after punch-in
        if buffer_crosses_midnight:
            # Special case: Buffer extends past midnight
            # Valid times: From 00:00 to allowed_end, OR from shift_end to 23:59
            # Invalid: Between allowed_end and shift_end (the gap)
            is_too_late = allowed_end < punch_time < shift_end
            print(f"   Midnight rollover logic: {allowed_end} < {punch_time} < {shift_end}? {is_too_late}")
        else:
            # Normal case: Buffer doesn't cross midnight
            # Valid times: Up to allowed_end
            is_too_late = punch_time > allowed_end
            print(f"   Normal logic: {punch_time} > {allowed_end}? {is_too_late}")

        print(f"   Final result: {'TOO_LATE' if is_too_late else 'VALID'}")

        if is_too_late:
            return (
                ShiftValidationResult.TOO_LATE,
                f"Cannot punch out - exceeded {cls.EXTENDED_BUFFER_HOURS}-hour buffer after shift end ({shift_end.strftime('%H:%M')}). "
                f"Your previous punch will be marked incomplete. Please punch in for your next shift.",
                None,  # No lower bound
                datetime.combine(date.today() + timedelta(days=1 if buffer_crosses_midnight else 0), allowed_end),
            )
        else:
            return (
                ShiftValidationResult.VALID,
                f"Punch out successful. Shift: {shift.start_time.strftime('%H:%M')} - {shift_end.strftime('%H:%M')}",
                None,  # No lower bound
                datetime.combine(date.today() + timedelta(days=1 if buffer_crosses_midnight else 0), allowed_end),
            )

    @classmethod
    def _validate_overnight_punch_in(
        cls, punch_time: time, allowed_start: time, allowed_end: time, shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """Validate punch in for overnight shifts"""

        # For overnight shifts, we need to handle two scenarios:
        # 1. Punch-in window might be entirely on the same day (e.g., 8:30 PM - 11:00 PM)
        # 2. Punch-in window might span midnight (rare case)

        # Check if the window spans midnight
        if allowed_start > allowed_end:
            # Window spans midnight (e.g., 11:30 PM to 1:00 AM next day)
            is_valid = punch_time >= allowed_start or punch_time <= allowed_end
        else:
            # Window is on same day (e.g., 8:30 PM to 11:00 PM)
            is_valid = allowed_start <= punch_time <= allowed_end

        if is_valid:
            return (
                ShiftValidationResult.VALID,
                f"Punch in allowed within overnight shift hours ({shift.start_time.strftime('%H:%M')} - {shift.calculated_end_time.strftime('%H:%M')})",
                datetime.combine(date.today(), allowed_start),
                (
                    datetime.combine(date.today() + timedelta(days=1), allowed_end)
                    if allowed_start > allowed_end
                    else datetime.combine(date.today(), allowed_end)
                ),
            )
        else:
            return (
                ShiftValidationResult.TOO_EARLY,
                f"Punch in outside allowed window for overnight shift. "
                f"Allowed from {allowed_start.strftime('%H:%M')} to {allowed_end.strftime('%H:%M')}.",
                datetime.combine(date.today(), allowed_start),
                (
                    datetime.combine(date.today() + timedelta(days=1), allowed_end)
                    if allowed_start > allowed_end
                    else datetime.combine(date.today(), allowed_end)
                ),
            )

    @classmethod
    def _validate_punch_out_with_datetime(
        cls, punch_time: datetime, allowed_start: time, allowed_end: time, shift: Shift, shift_date: date
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """
        Validate punch out using full datetime comparison (Unified Logic)

        User can punch out ANYTIME, but only up to 4 hours after shift ends.
        """
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time

        # Calculate buffer deadline
        # Default: Buffer deadline is on shift_date (Same Day)
        buffer_deadline_dt = datetime.combine(shift_date, allowed_end)

        # Logic to determine if buffer deadline belongs to next day:
        # 1. If shift is overnight, buffer is definitely next day (or even day after)
        # 2. If Regular shift but buffer wraps midnight (allowed_end < shift_end), it's next day

        if shift.is_overnight or shift.spans_midnight:
             # Overnight shift: Buffer is usually Next Day
             buffer_deadline_dt = datetime.combine(shift_date + timedelta(days=1), allowed_end)
             if allowed_end < shift_end:
                 # Buffer extends to day after tomorrow (e.g. shift ends 11 PM, buffer 6 hrs -> 5 AM)
                 # allowed_end (05:00) < shift_end (23:00) -> Wait, shift_end for overnight is 06:00.
                 # If shift ends 23:00 (Regular) and buffer ends 03:00 (Next Day). allowed_end < shift_end.
                 pass

             # Special case: Overnight shift ends before midnight (rare)? No.
             # If allowed_end < shift_end (e.g. shift end 06:00, buffer end 02:00?? No, buffer is +4h).
             # Buffer always > shift_end.
        else:
            # Regular shift
            if allowed_end < shift_end:
                # Buffer wraps midnight -> Next Day
                buffer_deadline_dt = datetime.combine(shift_date + timedelta(days=1), allowed_end)
            elif allowed_end < shift.start_time:
                 # Wrap midnight but still > shift_end? (e.g. 14:00-23:00, buffer 03:00)
                 # 03:00 < 23:00. Handled above.
                 # What if shift 20:00 - 04:00 (Overnight). Handled above.
                 pass

        # Robust calculation:
        # Start from shift end datetime and add buffer minutes
        shift_end_dt = cls.get_shift_end_datetime(shift_date, shift)
        buffer_minutes = cls.EXTENDED_BUFFER_HOURS * 60
        buffer_deadline_dt = shift_end_dt + timedelta(minutes=buffer_minutes)


        # Ensure punch_time is timezone-aware for comparison
        if punch_time.tzinfo is None:
            from datetime import timezone as tz
            punch_time = punch_time.replace(tzinfo=tz.utc)
        if buffer_deadline_dt.tzinfo is None:
            from datetime import timezone as tz
            buffer_deadline_dt = buffer_deadline_dt.replace(tzinfo=tz.utc)

        # Only check if punch_time is before the buffer deadline
        if punch_time <= buffer_deadline_dt:
            return (
                ShiftValidationResult.VALID,
                f"Punch out successful. Shift: {shift.start_time.strftime('%H:%M')} - {shift_end.strftime('%H:%M')}",
                None,  # No lower bound
                buffer_deadline_dt,
            )
        else:
            return (
                ShiftValidationResult.TOO_LATE,
                f"Cannot punch out - exceeded {cls.EXTENDED_BUFFER_HOURS}-hour buffer after shift end ({shift_end.strftime('%H:%M')}). "
                f"Your previous punch will be marked incomplete. Please punch in for your next shift.",
                None,  # No lower bound
                buffer_deadline_dt,
            )

    @classmethod
    def _validate_overnight_punch_out(
        cls, punch_time: time, allowed_start: time, allowed_end: time, shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """
        DEPRECATED: Legacy method for overnight punch out validation.
        Use _validate_overnight_punch_out_with_datetime instead for accurate validation.
        """
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time

        # For overnight shifts, the allowed window spans midnight
        # The punch out window starts on the same day (before midnight) and ends the next day (after midnight)
        # Example: allowed_start = 21:00 (9 PM), allowed_end = 10:30 (10:30 AM next day)
        # Valid punch times: >= 21:00 OR <= 10:30

        # Check if punch_time falls within the overnight window
        # Since allowed_start > allowed_end for overnight shifts, we use OR logic
        is_valid = punch_time >= allowed_start or punch_time <= allowed_end

        if is_valid:
            return (
                ShiftValidationResult.VALID,
                f"Punch out allowed within overnight shift hours ({shift.start_time.strftime('%H:%M')} - {shift_end.strftime('%H:%M')})",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today() + timedelta(days=1), allowed_end),
            )
        else:
            # Punch time is in the "dead zone" between allowed_end and allowed_start
            # Example: if window is 21:00 to 10:30, invalid times are 10:31 to 20:59
            return (
                ShiftValidationResult.TOO_LATE,
                f"Punch out outside allowed window for overnight shift. "
                f"Allowed from {allowed_start.strftime('%H:%M')} to {allowed_end.strftime('%H:%M')} next day. "
                f"Your punch out time falls outside this 4-hour buffer period.",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today() + timedelta(days=1), allowed_end),
            )

    @classmethod
    def _add_minutes_to_time(cls, time_obj: time, minutes: int) -> time:
        """Add minutes to a time object, handling day overflow"""
        dt = datetime.combine(date.today(), time_obj)
        dt += timedelta(minutes=minutes)
        return dt.time()

    @classmethod
    def _subtract_minutes_from_time(cls, time_obj: time, minutes: int) -> time:
        """Subtract minutes from a time object, handling day underflow"""
        dt = datetime.combine(date.today(), time_obj)
        dt -= timedelta(minutes=minutes)
        return dt.time()

    @classmethod
    def get_shift_info_with_grace_periods(cls, shift: Shift) -> dict:
        """Get shift information including grace period details"""
        if not shift:
            return {}

        if shift.code == cls.GENERAL_SHIFT or shift.name == cls.GENERAL_SHIFT:
            return {
                "shift_id": shift.id,
                "shift_name": shift.name,
                "shift_code": shift.code,
                "has_time_restrictions": False,
                "grace_period_applied": False,
                "message": "General shift allows punching at any time",
            }

        if shift.code in cls.NON_WORK_SHIFTS or shift.name in cls.NON_WORK_SHIFTS:
            return {
                "shift_id": shift.id,
                "shift_name": shift.name,
                "shift_code": shift.code,
                "has_time_restrictions": False,
                "grace_period_applied": False,
                "is_non_working_day": True,
                "message": f"This is a non-working day ({shift.code}). You can punch in/out to earn comp-off credits: 4-8 hours = 0.5 credit, 8+ hours = 1.0 credit.",
                "comp_off_info": {
                    "description": "Comp-off credit calculation",
                    "rules": [
                        {"hours": "4-8 hours", "credit": "0.5 comp-off credit"},
                        {"hours": "8+ hours", "credit": "1.0 comp-off credit"},
                    ],
                },
            }

        today = date.today()
        punch_in_start, punch_in_end = cls._calculate_punch_in_window(shift, today)
        punch_out_start, punch_out_end = cls._calculate_punch_out_window(shift, today)

        return {
            "shift_id": shift.id,
            "shift_name": shift.name,
            "shift_code": shift.code,
            "original_start_time": shift.start_time.strftime("%H:%M"),
            "original_end_time": (
                shift.end_time if shift.end_time else shift.calculated_end_time
            ).strftime("%H:%M"),
            "has_time_restrictions": True,
            "grace_period_applied": True,
            "grace_period_minutes": cls.GRACE_PERIOD_MINUTES,
            "punch_in_window": {
                "earliest": punch_in_start.strftime("%H:%M"),
                "latest": punch_in_end.strftime("%H:%M"),
            },
            "punch_out_window": {
                "earliest": punch_out_start.strftime("%H:%M"),
                "latest": punch_out_end.strftime("%H:%M"),
            },
            "is_overnight": shift.is_overnight or shift.spans_midnight,
        }
    @classmethod
    def get_shift_end_datetime(cls, shift_date: date, shift: Shift) -> datetime:
        """Helper to safely calculate shift end datetime"""
        if not shift:
             return datetime.combine(shift_date, time(0,0)) + timedelta(days=1)
        
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time
        
        if shift_end < shift.start_time:
             # Overnight shift: End is Next Day
             return datetime.combine(shift_date + timedelta(days=1), shift_end)
        else:
             # Regular shift: End is Same Day (usually)
             # But if shift spans midnight defined by property?
             if shift.is_overnight or shift.spans_midnight:
                  # Force next day logic if flagged overnight even if times look ordered? 
                  # (e.g. 01:00 - 09:00 IS overnight but times are ordered? No 01 < 09. Date is same?)
                  # If 01:00 - 09:00, it's same day relative to start.
                  return datetime.combine(shift_date, shift_end)
             else:
                  return datetime.combine(shift_date, shift_end)
