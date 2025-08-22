"""
Shift-based punch validation service with grace periods

This service handles:
- Punch validation for different shift types
- 30-minute grace periods for specific shifts
- Special handling for General Shift (no clause punching restrictions)
- Overnight shift handling
"""

from datetime import datetime, time, timedelta, date
from typing import Tuple, Optional
from enum import Enum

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
    GRACE_PERIOD_MINUTES = 30
    
    # Shift types that require grace period validation
    GRACE_PERIOD_SHIFTS = ["Morning", "Afternoon", "Evening", "Night"]
    
    # Shift type that allows punching anytime (no restrictions)
    GENERAL_SHIFT = "General"
    
    # Special shift codes that should not allow punching
    NON_WORK_SHIFTS = ["WO", "Holiday", "Comp OFF"]
    
    @classmethod
    def validate_punch_in(
        cls, 
        shift: Shift, 
        punch_time: datetime,
        shift_date: date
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
                None
            )
            
        # General shift has no time restrictions
        if shift.code == cls.GENERAL_SHIFT or shift.name == cls.GENERAL_SHIFT:
            return (
                ShiftValidationResult.GENERAL_SHIFT_ALLOWED,
                "General shift allows punch in at any time",
                None,
                None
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
        punch_in_time: Optional[datetime] = None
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
                None
            )
            
        # General shift has no time restrictions
        if shift.code == cls.GENERAL_SHIFT or shift.name == cls.GENERAL_SHIFT:
            return (
                ShiftValidationResult.GENERAL_SHIFT_ALLOWED,
                "General shift allows punch out at any time",
                None,
                None
            )
        
        # Get shift boundaries with grace period
        allowed_start, allowed_end = cls._calculate_punch_out_window(shift, shift_date)
        
        # Extract time component for comparison
        punch_time_only = punch_time.time()
        
        # Handle overnight shifts
        if shift.is_overnight or shift.spans_midnight:
            return cls._validate_overnight_punch_out(
                punch_time_only, allowed_start, allowed_end, shift
            )
        else:
            return cls._validate_regular_punch_out(
                punch_time_only, allowed_start, allowed_end, shift
            )
    
    @classmethod
    def _calculate_punch_in_window(
        cls, shift: Shift, shift_date: date
    ) -> Tuple[time, time]:
        """Calculate allowed punch in window with grace period"""
        shift_start = shift.start_time
        
        # Apply 30-minute grace period before shift start
        grace_start = cls._subtract_minutes_from_time(shift_start, cls.GRACE_PERIOD_MINUTES)
        
        # Allow punch in up to 30 min after shift start (for late arrivals)
        grace_end = cls._add_minutes_to_time(shift_start, 30)  # 2 hours
        
        return grace_start, grace_end
    
    @classmethod
    def _calculate_punch_out_window(
        cls, shift: Shift, shift_date: date
    ) -> Tuple[time, time]:
        """Calculate allowed punch out window with grace period"""
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time
        
        # Allow punch out from 30 minutes before shift end
        grace_start = cls._subtract_minutes_from_time(shift_end, cls.GRACE_PERIOD_MINUTES)
        
        # Allow punch out up to 30 minutes after shift end
        grace_end = cls._add_minutes_to_time(shift_end, cls.GRACE_PERIOD_MINUTES)
        
        return grace_start, grace_end
    
    @classmethod
    def _validate_regular_punch_in(
        cls, 
        punch_time: time, 
        allowed_start: time, 
        allowed_end: time, 
        shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """Validate punch in for regular (non-overnight) shifts"""
        
        if punch_time < allowed_start:
            return (
                ShiftValidationResult.TOO_EARLY,
                f"Cannot punch in before {allowed_start.strftime('%H:%M')}. "
                f"Shift starts at {shift.start_time.strftime('%H:%M')} "
                f"(30-minute grace period applied).",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end)
            )
        elif punch_time > allowed_end:
            return (
                ShiftValidationResult.TOO_LATE,
                f"Cannot punch in after {allowed_end.strftime('%H:%M')}. "
                f"Shift started at {shift.start_time.strftime('%H:%M')} "
                f"(2-hour late arrival window exceeded).",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end)
            )
        else:
            return (
                ShiftValidationResult.VALID,
                f"Punch in allowed within shift hours ({shift.start_time.strftime('%H:%M')} - {shift.calculated_end_time.strftime('%H:%M')})",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end)
            )
    
    @classmethod
    def _validate_regular_punch_out(
        cls,
        punch_time: time,
        allowed_start: time,
        allowed_end: time,
        shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """Validate punch out for regular (non-overnight) shifts"""
        
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time
        
        if punch_time < allowed_start:
            return (
                ShiftValidationResult.TOO_EARLY,
                f"Cannot punch out before {allowed_start.strftime('%H:%M')}. "
                f"Shift ends at {shift_end.strftime('%H:%M')} "
                f"(30-minute grace period applied).",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end)
            )
        elif punch_time > allowed_end:
            return (
                ShiftValidationResult.TOO_LATE,
                f"Cannot punch out after {allowed_end.strftime('%H:%M')}. "
                f"Shift ended at {shift_end.strftime('%H:%M')} "
                f"(30-minute grace period exceeded).",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end)
            )
        else:
            return (
                ShiftValidationResult.VALID,
                f"Punch out allowed within shift hours ({shift.start_time.strftime('%H:%M')} - {shift_end.strftime('%H:%M')})",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today(), allowed_end)
            )
    
    @classmethod
    def _validate_overnight_punch_in(
        cls,
        punch_time: time,
        allowed_start: time,
        allowed_end: time,
        shift: Shift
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
                datetime.combine(date.today() + timedelta(days=1), allowed_end) if allowed_start > allowed_end else datetime.combine(date.today(), allowed_end)
            )
        else:
            return (
                ShiftValidationResult.TOO_EARLY,
                f"Punch in outside allowed window for overnight shift. "
                f"Allowed from {allowed_start.strftime('%H:%M')} to {allowed_end.strftime('%H:%M')}.",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today() + timedelta(days=1), allowed_end) if allowed_start > allowed_end else datetime.combine(date.today(), allowed_end)
            )
    
    @classmethod
    def _validate_overnight_punch_out(
        cls,
        punch_time: time,
        allowed_start: time,
        allowed_end: time,
        shift: Shift
    ) -> Tuple[ShiftValidationResult, str, datetime, datetime]:
        """Validate punch out for overnight shifts"""
        
        shift_end = shift.end_time if shift.end_time else shift.calculated_end_time
        
        # For overnight shifts, the allowed window spans midnight
        if allowed_start <= punch_time or punch_time <= allowed_end:
            return (
                ShiftValidationResult.VALID,
                f"Punch out allowed within overnight shift hours ({shift.start_time.strftime('%H:%M')} - {shift_end.strftime('%H:%M')})",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today() + timedelta(days=1), allowed_end)
            )
        else:
            return (
                ShiftValidationResult.TOO_LATE,
                f"Punch out outside allowed window for overnight shift. "
                f"Allowed from {allowed_start.strftime('%H:%M')} to {allowed_end.strftime('%H:%M')} next day.",
                datetime.combine(date.today(), allowed_start),
                datetime.combine(date.today() + timedelta(days=1), allowed_end)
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
                "message": "General shift allows punching at any time"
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
                        {"hours": "8+ hours", "credit": "1.0 comp-off credit"}
                    ]
                }
            }
        
        today = date.today()
        punch_in_start, punch_in_end = cls._calculate_punch_in_window(shift, today)
        punch_out_start, punch_out_end = cls._calculate_punch_out_window(shift, today)
        
        return {
            "shift_id": shift.id,
            "shift_name": shift.name,
            "shift_code": shift.code,
            "original_start_time": shift.start_time.strftime('%H:%M'),
            "original_end_time": (shift.end_time if shift.end_time else shift.calculated_end_time).strftime('%H:%M'),
            "has_time_restrictions": True,
            "grace_period_applied": True,
            "grace_period_minutes": cls.GRACE_PERIOD_MINUTES,
            "punch_in_window": {
                "earliest": punch_in_start.strftime('%H:%M'),
                "latest": punch_in_end.strftime('%H:%M')
            },
            "punch_out_window": {
                "earliest": punch_out_start.strftime('%H:%M'),
                "latest": punch_out_end.strftime('%H:%M')
            },
            "is_overnight": shift.is_overnight or shift.spans_midnight
        }