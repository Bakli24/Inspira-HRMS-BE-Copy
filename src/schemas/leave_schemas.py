from datetime import date, datetime, timedelta
from typing import Any

from pydantic import BaseModel, Field, field_validator, validator

from src.models.leave import HolidayCategory, HolidayType, LeaveStatus


# Base schemas for common fields
class HolidayBase(BaseModel):
    """Base schema for Holiday"""

    name: str = Field(..., min_length=1, max_length=100, description="Holiday name")
    description: str | None = Field(None, description="Holiday description")
    holiday_date: date = Field(..., description="Holiday date")
    type: HolidayType = Field(default=HolidayType.FIXED, description="Holiday type (FIXED/OPTIONAL)")
    category: HolidayCategory = Field(default=HolidayCategory.PH, description="Holiday category (NH/PH)")

    @field_validator("type", mode="before")
    @classmethod
    def validate_holiday_type(cls, v):
        if isinstance(v, str):
            v = v.strip().upper()
            if "FIXED" in v or "COMPULSORY" in v:
                return HolidayType.FIXED
            if "OPTIONAL" in v or "FLOATING" in v:
                return HolidayType.OPTIONAL
            # Default mapping for old values
            if v in ["PH", "NH", "MANDATORY", "ALL"]:
                return HolidayType.FIXED
        return v

    @field_validator("category", mode="before")
    @classmethod
    def validate_holiday_category(cls, v):
        if isinstance(v, str):
            v = v.strip().upper()
            if "NH" in v or "NATIONAL" in v:
                return HolidayCategory.NH
            if "PH" in v or "PUBLIC" in v:
                return HolidayCategory.PH
            # Default to PH if unclear
            return HolidayCategory.PH
        return v
    state: list[str] = Field(default=[], description="State list (empty for company-wide)")
    location_id: str | None = Field(None, description="Optional location ID to derive state from")
    is_active: bool = Field(default=True, description="Whether holiday is active")
    is_recurring: bool = Field(default=False, description="Whether holiday recurs annually")


class HolidayCreate(HolidayBase):
    """Schema for creating a holiday"""

    pass

    @field_validator("holiday_date", mode="before")
    @classmethod
    def validate_holiday_date(cls, v):
        # logging for debugging
        # print(f"DEBUG VALIDATOR | Input: {v} | Type: {type(v)}")
        
        if isinstance(v, (int, float)):
            # Handle Excel serial dates (days since 1899-12-30)
            return date(1899, 12, 30) + timedelta(days=int(v))
        
        if isinstance(v, datetime):
            return v.date()
            
        if isinstance(v, str):
            v = v.strip()
            # Try numeric first (in case it's a stringified Excel date)
            if v.replace('.', '', 1).isdigit():
                try:
                    return date(1899, 12, 30) + timedelta(days=int(float(v)))
                except (ValueError, OverflowError):
                    pass
            
            # Try standard formats
            for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%y", "%d/%m/%y"):
                try:
                    return datetime.strptime(v, fmt).date()
                except ValueError:
                    continue
        return v


class HolidayUpdate(BaseModel):
    """Schema for updating a holiday"""

    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = Field(None)
    holiday_date: date | None = Field(None)
    type: HolidayType | None = Field(None)
    category: HolidayCategory | None = Field(None)
    state: list[str] | None = Field(None)
    is_active: bool | None = Field(None)
    is_recurring: bool | None = Field(None)

    @field_validator("type", mode="before")
    @classmethod
    def validate_holiday_type(cls, v):
        if v is None:
            return v
        if isinstance(v, str):
            v = v.strip().upper()
            if "FIXED" in v or "COMPULSORY" in v:
                return HolidayType.FIXED
            if "OPTIONAL" in v or "FLOATING" in v:
                return HolidayType.OPTIONAL
            if v in ["PH", "NH", "MANDATORY", "ALL"]:
                return HolidayType.FIXED
        return v

    @field_validator("category", mode="before")
    @classmethod
    def validate_holiday_category(cls, v):
        if v is None:
            return v
        if isinstance(v, str):
            v = v.strip().upper()
            if "NH" in v or "NATIONAL" in v:
                return HolidayCategory.NH
            if "PH" in v or "PUBLIC" in v:
                return HolidayCategory.PH
        return v

    @field_validator("holiday_date", mode="before")
    @classmethod
    def validate_holiday_date(cls, v):
        if v is None or v == "":
            return None
        if isinstance(v, date) and not isinstance(v, datetime):
            return v
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, str):
            v = v.strip()
            # Try standard formats
            for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
                try:
                    return datetime.strptime(v, fmt).date()
                except ValueError:
                    continue
        return v


class HolidayResponse(HolidayBase):
    """Schema for holiday response"""

    holiday_id: str = Field(..., description="Holiday UUID")
    created_at: datetime
    updated_at: datetime
    created_by_id: str | None = Field(None, description="Creator employee ID")
    updated_by_id: str | None = Field(None, description="Last updater employee ID")

    # Related data
    state_names: list[str] | None = Field(None, description="State names if state-specific")
    created_by_name: str | None = Field(None, description="Creator name")
    is_mandatory: bool = Field(default=False, description="Whether holiday is mandatory/compulsory")
    is_optional: bool = Field(default=False, description="Whether holiday is optional")
    is_company_wide: bool = Field(default=True, description="Whether holiday is company-wide")
    holiday_type: str | None = Field(None, description="Explicit NH/PH code")
    class Config:
        from_attributes = True


# Leave Balance schemas
class LeaveBalanceBase(BaseModel):
    """Base schema for Leave Balance"""

    leave_type_id: str = Field(..., description="Leave type UUID")
    year: int = Field(..., ge=2020, le=2050, description="Calendar year")
    total_entitled: float = Field(default=0.0, ge=0, description="Total entitled days")
    used: float = Field(default=0.0, ge=0, description="Days used")
    available: float = Field(default=0.0, ge=0, description="Available days")
    carried_forward: float = Field(default=0.0, ge=0, description="Days carried from previous year")


class LeaveBalanceCreate(LeaveBalanceBase):
    """Schema for creating leave balance"""

    employee_id: str = Field(..., description="Employee UUID")


class LeaveBalanceUpdate(BaseModel):
    """Schema for updating leave balance"""

    total_entitled: float | None = Field(None, ge=0)
    used: float | None = Field(None, ge=0)
    available: float | None = Field(None, ge=0)
    carried_forward: float | None = Field(None, ge=0)


class LeaveBalanceResponse(LeaveBalanceBase):
    """Schema for leave balance response"""

    id: str = Field(..., description="Balance record UUID")
    employee_id: str = Field(..., description="Employee UUID")
    is_active: bool
    created_at: datetime
    updated_at: datetime

    # Computed fields
    remaining: float = Field(..., description="Remaining available days")
    leave_type_name: str | None = Field(None, description="Leave type name")

    class Config:
        from_attributes = True


# Leave Application schemas
class LeaveApplicationBase(BaseModel):
    """Base schema for Leave Application"""

    leave_type_id: str = Field(..., description="Leave type UUID")
    start_date: date = Field(..., description="Leave start date")
    end_date: date = Field(..., description="Leave end date")
    reason: str | None = Field(None, max_length=1000, description="Reason for leave")
    emergency_contact: str | None = Field(None, max_length=255, description="Emergency contact")
    is_half_day: bool = Field(default=False, description="Is this a half-day leave")

    @validator("end_date")
    def validate_end_date(cls, v, values):
        if "start_date" in values and v < values["start_date"]:
            raise ValueError("End date must be after or equal to start date")
        return v

    @validator("start_date")
    def validate_start_date(cls, v):
        if v < date.today():
            raise ValueError("Leave start date cannot be in the past")
        return v


class LeaveApplicationCreate(LeaveApplicationBase):
    """Schema for creating leave application"""

    pass


class LeaveApplicationUpdate(BaseModel):
    """Schema for updating leave application"""

    leave_type_id: str | None = Field(None)
    start_date: date | None = Field(None)
    end_date: date | None = Field(None)
    reason: str | None = Field(None, max_length=1000)
    emergency_contact: str | None = Field(None, max_length=255)
    is_half_day: bool | None = Field(None)


class LeaveApplicationApproval(BaseModel):
    """Schema for approving/rejecting leave application"""

    status: LeaveStatus = Field(..., description="New status (APPROVED/REJECTED)")
    comments: str | None = Field(None, max_length=1000, description="Reviewer comments")

    @validator("status")
    def validate_status(cls, v):
        if v not in [LeaveStatus.APPROVED, LeaveStatus.REJECTED]:
            raise ValueError("Status must be either APPROVED or REJECTED")
        return v


class LeaveApplicationResponse(BaseModel):
    """Schema for leave application response"""

    id: str = Field(..., description="Application UUID")
    employee_id: str = Field(..., description="Employee UUID")

    # Leave details - no validation needed for response data
    leave_type_id: str = Field(..., description="Leave type UUID")
    start_date: date = Field(..., description="Leave start date")
    end_date: date = Field(..., description="Leave end date")
    reason: str | None = Field(None, max_length=1000, description="Reason for leave")
    emergency_contact: str | None = Field(None, max_length=255, description="Emergency contact")
    is_half_day: bool = Field(default=False, description="Is this a half-day leave")

    status: LeaveStatus
    total_days: float = Field(..., description="Total leave days")
    working_days: float = Field(..., description="Working days affected")
    applied_on: datetime

    # Approval details
    reviewed_by_id: str | None = Field(None, description="Reviewer employee ID")
    reviewed_on: datetime | None = Field(None, description="Review date")
    reviewer_comments: str | None = Field(None, description="Reviewer comments")

    # HR approval
    hr_approved_by_id: str | None = Field(None, description="HR approver employee ID")
    hr_approved_on: datetime | None = Field(None, description="HR approval date")
    hr_comments: str | None = Field(None, description="HR comments")

    # Computed fields
    duration_text: str = Field(..., description="Human-readable duration")
    is_pending: bool = Field(..., description="Is application pending")
    is_approved: bool = Field(..., description="Is application approved")

    # Related data
    employee_name: str | None = Field(None, description="Employee name")
    reviewer_name: str | None = Field(None, description="Reviewer name")
    hr_approver_name: str | None = Field(None, description="HR approver name")
    leave_type_name: str | None = Field(None, description="Leave type name")

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# List and filter schemas
class HolidayListQuery(BaseModel):
    """Query parameters for holiday list"""

    year: int | None = Field(None, ge=2020, le=2050, description="Filter by year")
    month: int | None = Field(None, ge=1, le=12, description="Filter by month")
    type: HolidayType | None = Field(None, description="Filter by holiday type")
    state: str | None = Field(None, description="Filter by state")
    is_active: bool | None = Field(None, description="Filter by active status")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


class LeaveApplicationListQuery(BaseModel):
    """Query parameters for leave application list"""

    employee_id: str | None = Field(None, description="Filter by employee")
    leave_type_id: str | None = Field(None, description="Filter by leave type ID")
    status: LeaveStatus | None = Field(None, description="Filter by status")
    start_date: date | None = Field(None, description="Filter by start date (from)")
    end_date: date | None = Field(None, description="Filter by end date (to)")
    year: int | None = Field(None, ge=2020, le=2050, description="Filter by year")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


class LeaveBalanceListQuery(BaseModel):
    """Query parameters for leave balance list"""

    employee_id: str | None = Field(None, description="Filter by employee")
    leave_type_id: str | None = Field(None, description="Filter by leave type ID")
    year: int | None = Field(None, ge=2020, le=2050, description="Filter by year")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


# Summary and statistics schemas
class LeaveSummary(BaseModel):
    """Leave summary for employee"""

    employee_id: str
    employee_name: str
    year: int
    total_applications: int
    approved_applications: int
    pending_applications: int
    rejected_applications: int
    total_days_taken: float

    # Balance summary
    leave_balances: list[LeaveBalanceResponse]


class LeaveStatistics(BaseModel):
    """Leave statistics for organization"""

    total_applications: int = Field(..., description="Total applications")
    pending_applications: int = Field(..., description="Pending applications")
    approved_applications: int = Field(..., description="Approved applications")
    rejected_applications: int = Field(..., description="Rejected applications")

    # By leave type
    applications_by_type: dict[str, int] = Field(..., description="Applications by leave type")
    days_by_type: dict[str, float] = Field(..., description="Days taken by leave type")

    # Recent activity
    recent_applications: list[LeaveApplicationResponse] = Field(
        ..., description="Recent applications"
    )

    # Upcoming holidays
    upcoming_holidays: list[HolidayResponse] = Field(..., description="Upcoming holidays")


# Bulk operations schemas
class HolidayBulkCreate(BaseModel):
    """Schema for bulk creating holidays"""

    holidays: list[HolidayCreate] = Field(..., min_items=1, max_items=50)


class LeaveBalanceBulkUpdate(BaseModel):
    """Schema for bulk updating leave balances"""

    updates: list[dict[str, Any]] = Field(..., min_items=1, max_items=100)
    year: int = Field(..., ge=2020, le=2050)


# Response wrappers
class YearlyHolidaySummary(BaseModel):
    """Summary of holidays for a year"""

    total: int
    mandatory: int
    optional: int
    year: int | None = None
    month: int | None = None
    location_context: str | None = None
class HolidayListResponse(BaseModel):
    """Response for holiday list"""

    holidays: list[HolidayResponse]
    total: int
    skip: int
    limit: int
    monthly_grouped: dict[str, list[HolidayResponse]] | None = None
    summary: YearlyHolidaySummary | None = None


class LeaveApplicationListResponse(BaseModel):
    """Response for leave application list"""

    applications: list[LeaveApplicationResponse]
    total: int
    skip: int
    limit: int


class LeaveBalanceListResponse(BaseModel):
    """Response for leave balance list"""

    balances: list[LeaveBalanceResponse]
    total: int
    skip: int
    limit: int
