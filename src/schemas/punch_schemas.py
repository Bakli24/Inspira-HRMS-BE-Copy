"""Pydantic schemas for punch in/out operations"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator
from src.schemas.regularization_schemas import RegularizationReasonEnum


class ShiftInfoResponse(BaseModel):
    """Schema for shift information in punch responses"""

    shift_id: UUID | None
    shift_name: str | None
    shift_code: str | None
    start_time: str | None  # HH:MM format
    end_time: str | None  # HH:MM format
    duration_hours: float | None
    total_work_hours: float | None  # Excluding breaks
    is_overnight: bool | None
    shift_type: str | None
    color_code: str | None

    # From roster mapping
    assigned_from_roster: bool = False
    roster_date: date | None
    is_week_off: bool | None
    roster_location: str | None
    is_holiday: bool | None = False
    holiday_name: str | None = None

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "shift_id": "550e8400-e29b-41d4-a716-446655440000",
                "shift_name": "Morning Shift",
                "shift_code": "M",
                "start_time": "09:00",
                "end_time": "18:00",
                "duration_hours": 9.0,
                "total_work_hours": 8.0,
                "is_overnight": False,
                "shift_type": "REGULAR",
                "color_code": "#3498db",
                "assigned_from_roster": True,
                "roster_date": "2025-01-15",
                "is_week_off": False,
                "roster_location": "Main Office",
            }
        }


class PunchLocationRequest(BaseModel):
    """Schema for punch location data from client"""

    lat: float = Field(..., ge=-90, le=90, description="Latitude coordinate")
    long: float = Field(..., ge=-180, le=180, description="Longitude coordinate")
    accuracy: float | None = Field(None, ge=0, description="GPS accuracy in meters")


class DeviceInfoRequest(BaseModel):
    """Schema for device information"""

    device_type: str = Field(..., description="Device type: MOBILE, WEB, KIOSK")
    device_info: str | None = Field(None, description="Device details (user agent, model, etc.)")
    app_version: str | None = Field(None, description="App version if applicable")


class PunchInRequest(BaseModel):
    """Schema for punch in request"""

    location: PunchLocationRequest
    device: DeviceInfoRequest
    notes: str | None = Field(None, max_length=500, description="Optional punch notes")
    punch_time: datetime | None = Field(
        None,
        description="Optional punch time from client. If not provided, server time will be used.",
    )
    timezone: str = Field(
        ...,
        description="Client's timezone (e.g., 'Asia/Kolkata', 'America/New_York'). Required for accurate shift date calculation in global deployment.",
        max_length=50,
    )
    local_time: datetime | None = Field(
        None,
        description="Client's current local time for timezone validation and shift date calculation.",
    )

    @validator("timezone")
    def validate_timezone(cls, v):
        """Validate timezone format"""
        if v is not None:
            try:
                import pytz
                pytz.timezone(v)
            except pytz.UnknownTimeZoneError:
                raise ValueError(f"Invalid timezone: {v}")
        return v

    @validator("local_time")
    def validate_local_time_with_timezone(cls, v, values):
        """Ensure local_time and timezone are provided together"""
        timezone_val = values.get("timezone")
        if timezone_val and not v:
            raise ValueError("local_time is required when timezone is provided")
        if v and not timezone_val:
            raise ValueError("timezone is required when local_time is provided")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "location": {"lat": 12.9716, "long": 77.5946, "accuracy": 5.0},
                "device": {
                    "device_type": "MOBILE",
                    "device_info": "iPhone 14 Pro",
                    "app_version": "1.0.0",
                },
                "notes": "Arrived on time",
                "punch_time": "2025-01-15T09:00:00Z",
                "timezone": "Asia/Kolkata",
                "local_time": "2025-01-15T14:30:00",
            }
        }


class PunchOutRequest(BaseModel):
    """Schema for punch out request"""

    location: PunchLocationRequest
    device: DeviceInfoRequest
    break_time_taken: float | None = Field(None, ge=0, le=24, description="Break time in hours")
    notes: str | None = Field(None, max_length=500, description="Optional punch notes")
    punch_time: datetime | None = Field(
        None,
        description="Optional punch time from client. If not provided, server time will be used.",
    )
    timezone: str = Field(
        ...,
        description="Client's timezone (e.g., 'Asia/Kolkata', 'America/New_York'). Required for accurate shift date calculation in global deployment.",
        max_length=50,
    )
    local_time: datetime | None = Field(
        None,
        description="Client's current local time for timezone validation and shift date calculation.",
    )

    @validator("timezone")
    def validate_timezone(cls, v):
        """Validate timezone format"""
        if v is not None:
            try:
                import pytz
                pytz.timezone(v)
            except pytz.UnknownTimeZoneError:
                raise ValueError(f"Invalid timezone: {v}")
        return v

    @validator("local_time")
    def validate_local_time_with_timezone(cls, v, values):
        """Ensure local_time and timezone are provided together"""
        timezone_val = values.get("timezone")
        if timezone_val and not v:
            raise ValueError("local_time is required when timezone is provided")
        if v and not timezone_val:
            raise ValueError("timezone is required when local_time is provided")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "location": {"lat": 12.9716, "long": 77.5946, "accuracy": 5.0},
                "device": {
                    "device_type": "MOBILE",
                    "device_info": "iPhone 14 Pro",
                    "app_version": "1.0.0",
                },
                "break_time_taken": 1.0,
                "notes": "Completed all tasks",
                "punch_time": "2025-01-15T18:00:00Z",
                "timezone": "Asia/Kolkata",
                "local_time": "2025-01-15T23:30:00",
            }
        }


class PunchRecordResponse(BaseModel):
    """Schema for punch record response"""

    punch_id: UUID
    employee_id: UUID
    date: date
    punch_in: datetime | None
    punch_out: datetime | None
    total_hours: Decimal | None

    # Location data
    lat: Decimal | None
    long: Decimal | None
    expected_lat: Decimal | None
    expected_long: Decimal | None

    # Validation results
    location_validation_status: str | None
    distance_from_office: Decimal | None
    geo_fence_radius: Decimal | None

    # Work hours breakdown
    regular_hours: Decimal | None
    overtime_hours: Decimal | None
    break_time_taken: Decimal | None

    # Status flags
    punch_status: str
    is_late: bool
    is_early_out: bool
    is_holiday: bool
    is_weekend: bool

    # Device info
    device_type: str | None
    remote_ip: str | None

    # Warning message for location/validation issues
    warning_message: str | None = Field(
        None,
        description="Warning message if punch was allowed despite validation issues",
    )

    # Shift information from roster
    shift_info: ShiftInfoResponse | None

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PunchStatusResponse(BaseModel):
    """Schema for current punch status"""

    is_punched_in: bool
    current_punch_record: PunchRecordResponse | None
    today_total_hours: Decimal | None

    # Enhanced shift information
    shift_info: ShiftInfoResponse | None
    history_records: list[PunchRecordResponse] = []

    # Legacy fields for backward compatibility
    shift_start_time: str | None
    shift_end_time: str | None
    expected_location: dict[str, float] | None
    geo_fence_radius: float = 100.0

    class Config:
        json_schema_extra = {
            "example": {
                "is_punched_in": True,
                "current_punch_record": {
                    "punch_id": "550e8400-e29b-41d4-a716-446655440000",
                    "punch_in": "2025-01-15T09:00:00Z",
                    "location_validation_status": "VALID",
                },
                "today_total_hours": "7.5",
                "shift_info": {
                    "shift_name": "Morning Shift",
                    "shift_code": "M",
                    "start_time": "09:00",
                    "end_time": "18:00",
                    "assigned_from_roster": True,
                    "is_week_off": False,
                },
                "shift_start_time": "09:00",
                "shift_end_time": "18:00",
                "expected_location": {"lat": 12.9716, "long": 77.5946},
                "geo_fence_radius": 100.0,
            }
        }


class AttendanceRecordResponse(BaseModel):
    """Schema for attendance record response"""

    id: UUID
    employee_id: UUID
    attendance_date: date

    # Attendance summary
    first_punch_in: datetime | None
    last_punch_out: datetime | None

    # Work hours
    total_hours_worked: Decimal | None
    regular_hours: Decimal | None
    overtime_hours: Decimal | None
    break_time_taken: Decimal | None

    # Status
    attendance_status: str  # PRESENT, ABSENT, HALF_DAY, PUNCHED_IN, LEAVE, PUBLIC_HOLIDAY, GENERAL_HOLIDAY, WEEK_OFF
    punch_status: str | None  # VALID, REGULARIZED, INVALID, etc.
    validation_notes: str | None  # Notes about regularization or validation
    is_holiday: bool
    is_weekend: bool
    is_leave: bool
    roster_shift_code: str | None  # Shift code from roster (PH, GH, WO, etc.)

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AttendanceHistoryQuery(BaseModel):
    """Schema for attendance history query parameters"""

    start_date: date | None = Field(None, description="Start date for history")
    end_date: date | None = Field(None, description="End date for history")
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(30, ge=1, le=100, description="Items per page")

    @validator("end_date")
    def end_date_after_start_date(cls, v, values):
        if v and values.get("start_date") and v < values["start_date"]:
            raise ValueError("end_date must be after start_date")
        return v


class AttendanceHistoryResponse(BaseModel):
    """Schema for attendance history response"""

    records: list[AttendanceRecordResponse]
    total_count: int
    page: int
    page_size: int
    total_pages: int

    # Summary stats
    total_work_days: int
    total_hours_worked: Decimal
    average_hours_per_day: Decimal
    late_days: int
    early_out_days: int


class PunchValidationResponse(BaseModel):
    """Schema for punch validation response"""

    is_valid: bool
    validation_message: str
    distance_from_office: float | None
    allowed_radius: float
    shift_timing_valid: bool
    shift_message: str | None

    class Config:
        json_schema_extra = {
            "example": {
                "is_valid": True,
                "validation_message": "Punch location is valid",
                "distance_from_office": 45.2,
                "allowed_radius": 100.0,
                "shift_timing_valid": True,
                "shift_message": "Within shift timing",
            }
        }


class ErrorResponse(BaseModel):
    """Schema for error responses"""

    error: str
    message: str
    details: dict[str, Any] | None = None

    class Config:
        json_schema_extra = {
            "example": {
                "error": "VALIDATION_ERROR",
                "message": "Punch location is outside allowed geo-fence",
                "details": {"distance_from_office": 250.5, "allowed_radius": 100.0},
            }
        }


class EmployeeAttendanceStatusResponse(BaseModel):
    """Schema for employee attendance status on a specific date"""

    employee_id: UUID
    employee_code: str
    employee_name: str
    attendance_date: date
    shift_info: ShiftInfoResponse | None
    punch_record: PunchRecordResponse | None
    attendance_status: str | None  # PRESENT, ABSENT, HALF_DAY, PUNCHED_IN, etc.
    total_hours_worked: Decimal | None
    is_holiday: bool | None
    is_weekend: bool | None
    is_leave: bool | None
    validation_notes: str | None

    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "employee_id": "550e8400-e29b-41d4-a716-446655440000",
                "employee_code": "IEIPL2708",
                "employee_name": "John Doe",
                "attendance_date": "2025-01-15",
                "shift_info": {
                    "shift_name": "Morning Shift",
                    "shift_code": "M",
                    "start_time": "09:00",
                    "end_time": "18:00"
                },
                "punch_record": {
                    "punch_in": "2025-01-15T09:15:00Z",
                    "punch_out": "2025-01-15T18:30:00Z",
                    "total_hours": "9.25"
                },
                "attendance_status": "PRESENT",
                "total_hours_worked": "9.25",
                "is_holiday": False,
                "is_weekend": False,
                "is_leave": False,
                "validation_notes": "Normal attendance"
            }
        }


class UpdatePunchTimesRequest(BaseModel):
    """Schema for updating punch in/out times"""

    punch_in: datetime | None = Field(None, description="New punch in time (UTC)")
    punch_out: datetime | None = Field(None, description="New punch out time (UTC)")
    reason: str = Field(..., description="Reason for the time override")
    override_validation: bool = Field(False, description="Override location/timing validations")

    @validator('reason')
    def validate_reason(cls, v):
        if not v or len(v.strip()) < 10:
            raise ValueError('Reason must be at least 10 characters long')
        return v.strip()

    @validator('punch_out')
    def validate_punch_times(cls, v, values):
        if 'punch_in' in values and values['punch_in'] and v:
            if v <= values['punch_in']:
                raise ValueError('Punch out time must be after punch in time')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "punch_in": "2025-01-15T09:00:00Z",
                "punch_out": "2025-01-15T18:00:00Z",
                "reason": "Correcting punch time due to system sync issue during employee onboarding",
                "override_validation": True
            }
        }


class UpdatePunchTimesResponse(BaseModel):
    """Schema for punch times update response"""

    success: bool
    message: str
    updated_punch_record: PunchRecordResponse | None
    previous_values: dict[str, Any] | None
    audit_details: dict[str, Any] | None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Punch times updated successfully",
                "updated_punch_record": {
                    "punch_in": "2025-01-15T09:00:00Z",
                    "punch_out": "2025-01-15T18:00:00Z",
                    "total_hours": "9.00"
                },
                "previous_values": {
                    "punch_in": "2025-01-15T09:15:00Z",
                    "punch_out": "2025-01-15T18:30:00Z"
                },
                "audit_details": {
                    "modified_by": "hr_manager_user",
                    "reason": "System sync correction",
                    "timestamp": "2025-01-15T20:00:00Z"
                }
            }
        }


class HrPunchOverrideRequest(BaseModel):
    """Schema for HR punch override request (requires manager approval)"""

    proposed_punch_in: datetime | None = Field(
        None,
        description="Proposed punch in time (in client timezone or UTC)"
    )
    proposed_punch_out: datetime | None = Field(
        None,
        description="Proposed punch out time (in client timezone or UTC)"
    )
    override_reason: str = Field(
        ...,
        description="Reason for the override (required for approval flow)"
    )
    reason_code: Optional[RegularizationReasonEnum] = Field(
        None,
        description="Standardized reason code (e.g., CLIENT_HOLIDAY)"
    )

    @validator('override_reason')
    def validate_reason(cls, v):
        if not v or len(v.strip()) < 10:
            raise ValueError('Override reason must be at least 10 characters long')
        if len(v.strip()) > 500:
            raise ValueError('Override reason must not exceed 500 characters')
        return v.strip()

    @validator('proposed_punch_out')
    def validate_punch_times(cls, v, values):
        """Validate that punch out is after punch in"""
        if 'proposed_punch_in' in values and values['proposed_punch_in'] and v:
            # Convert to naive datetime for comparison if needed
            punch_in = values['proposed_punch_in']
            punch_out = v

            # Remove timezone info for comparison
            if punch_in.tzinfo:
                punch_in = punch_in.replace(tzinfo=None)
            if punch_out.tzinfo:
                punch_out = punch_out.replace(tzinfo=None)

            if punch_out < punch_in:
                raise ValueError('Proposed punch out time must be after or equal to proposed punch in time')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "proposed_punch_in": "2025-11-27T09:00:00",
                "proposed_punch_out": "2025-11-27T18:00:00",
                "override_reason": "Employee forgot to punch in/out. Verified with security logs and CCTV footage."
            }
        }


class HrPunchOverrideResponse(BaseModel):
    """Schema for HR punch override response"""

    success: bool
    message: str
    approval_request_id: int
    status: str  # PENDING, APPROVED, REJECTED
    employee_code: str
    employee_name: str
    target_date: str  # ISO format date string
    approver_id: UUID | None
    approver_name: str | None

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Override request submitted successfully. Awaiting manager approval.",
                "approval_request_id": 12345,
                "status": "PENDING",
                "employee_code": "IEIPL2416",
                "employee_name": "John Doe",
                "target_date": "2025-11-27",
                "approver_id": "550e8400-e29b-41d4-a716-446655440000",
                "approver_name": "Jane Smith"
            }
        }


class HrPunchOverrideApprovalResponse(BaseModel):
    """Schema for HR punch override approval/rejection response"""

    success: bool
    message: str
    approval_request_id: int
    status: str  # APPROVED or REJECTED
    employee_code: str
    target_date: str  # ISO format date string
    decision_reason: str
    punch_record_id: UUID | None = Field(
        None,
        description="Punch record ID if approved (null if rejected)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Override request approved successfully",
                "approval_request_id": 12345,
                "status": "APPROVED",
                "employee_code": "IEIPL2416",
                "target_date": "2025-11-27",
                "decision_reason": "Request verified and approved",
                "punch_record_id": "550e8400-e29b-41d4-a716-446655440000"
            }
        }
