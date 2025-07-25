from datetime import datetime, date
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, validator
from enum import Enum

from src.models.leave import HolidayType, LeaveType, LeaveStatus


# Base schemas for common fields
class HolidayBase(BaseModel):
    """Base schema for Holiday"""
    name: str = Field(..., min_length=1, max_length=100, description="Holiday name")
    description: Optional[str] = Field(None, description="Holiday description")
    holiday_date: date = Field(..., description="Holiday date")
    type: HolidayType = Field(default=HolidayType.ALL, description="Holiday type (ALL/OPTIONAL)")
    location_id: Optional[str] = Field(None, description="Location ID (null for company-wide)")
    is_active: bool = Field(default=True, description="Whether holiday is active")
    is_recurring: bool = Field(default=False, description="Whether holiday recurs annually")


class HolidayCreate(HolidayBase):
    """Schema for creating a holiday"""
    pass
    
    @validator('holiday_date')
    def validate_holiday_date(cls, v):
        if v < date.today():
            raise ValueError('Holiday date cannot be in the past')
        return v


class HolidayUpdate(BaseModel):
    """Schema for updating a holiday"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None)
    holiday_date: Optional[date] = Field(None)
    type: Optional[HolidayType] = Field(None)
    location_id: Optional[str] = Field(None)
    is_active: Optional[bool] = Field(None)
    is_recurring: Optional[bool] = Field(None)


class HolidayResponse(HolidayBase):
    """Schema for holiday response"""
    holiday_id: str = Field(..., description="Holiday UUID")
    created_at: datetime
    updated_at: datetime
    created_by_id: Optional[str] = Field(None, description="Creator employee ID")
    updated_by_id: Optional[str] = Field(None, description="Last updater employee ID")
    
    # Related data
    location_name: Optional[str] = Field(None, description="Location name if location-specific")
    created_by_name: Optional[str] = Field(None, description="Creator name")
    
    class Config:
        from_attributes = True


# Leave Balance schemas
class LeaveBalanceBase(BaseModel):
    """Base schema for Leave Balance"""
    leave_type: LeaveType = Field(..., description="Type of leave")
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
    total_entitled: Optional[float] = Field(None, ge=0)
    used: Optional[float] = Field(None, ge=0)
    available: Optional[float] = Field(None, ge=0)
    carried_forward: Optional[float] = Field(None, ge=0)


class LeaveBalanceResponse(LeaveBalanceBase):
    """Schema for leave balance response"""
    id: str = Field(..., description="Balance record UUID")
    employee_id: str = Field(..., description="Employee UUID")
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    # Computed fields
    remaining: float = Field(..., description="Remaining available days")
    
    class Config:
        from_attributes = True


# Leave Application schemas
class LeaveApplicationBase(BaseModel):
    """Base schema for Leave Application"""
    leave_type: LeaveType = Field(..., description="Type of leave")
    start_date: date = Field(..., description="Leave start date")
    end_date: date = Field(..., description="Leave end date")
    reason: Optional[str] = Field(None, max_length=1000, description="Reason for leave")
    emergency_contact: Optional[str] = Field(None, max_length=255, description="Emergency contact")
    is_half_day: bool = Field(default=False, description="Is this a half-day leave")
    
    @validator('end_date')
    def validate_end_date(cls, v, values):
        if 'start_date' in values and v < values['start_date']:
            raise ValueError('End date must be after or equal to start date')
        return v
    
    @validator('start_date')
    def validate_start_date(cls, v):
        if v < date.today():
            raise ValueError('Leave start date cannot be in the past')
        return v


class LeaveApplicationCreate(LeaveApplicationBase):
    """Schema for creating leave application"""
    pass


class LeaveApplicationUpdate(BaseModel):
    """Schema for updating leave application"""
    leave_type: Optional[LeaveType] = Field(None)
    start_date: Optional[date] = Field(None)
    end_date: Optional[date] = Field(None)
    reason: Optional[str] = Field(None, max_length=1000)
    emergency_contact: Optional[str] = Field(None, max_length=255)
    is_half_day: Optional[bool] = Field(None)


class LeaveApplicationApproval(BaseModel):
    """Schema for approving/rejecting leave application"""
    status: LeaveStatus = Field(..., description="New status (APPROVED/REJECTED)")
    comments: Optional[str] = Field(None, max_length=1000, description="Reviewer comments")
    
    @validator('status')
    def validate_status(cls, v):
        if v not in [LeaveStatus.APPROVED, LeaveStatus.REJECTED]:
            raise ValueError('Status must be either APPROVED or REJECTED')
        return v


class LeaveApplicationResponse(LeaveApplicationBase):
    """Schema for leave application response"""
    id: str = Field(..., description="Application UUID")
    employee_id: str = Field(..., description="Employee UUID")
    status: LeaveStatus
    total_days: float = Field(..., description="Total leave days")
    working_days: float = Field(..., description="Working days affected")
    applied_on: datetime
    
    # Approval details
    reviewed_by_id: Optional[str] = Field(None, description="Reviewer employee ID")
    reviewed_on: Optional[datetime] = Field(None, description="Review date")
    reviewer_comments: Optional[str] = Field(None, description="Reviewer comments")
    
    # HR approval
    hr_approved_by_id: Optional[str] = Field(None, description="HR approver employee ID")
    hr_approved_on: Optional[datetime] = Field(None, description="HR approval date")
    hr_comments: Optional[str] = Field(None, description="HR comments")
    
    # Computed fields
    duration_text: str = Field(..., description="Human-readable duration")
    is_pending: bool = Field(..., description="Is application pending")
    is_approved: bool = Field(..., description="Is application approved")
    
    # Related data
    employee_name: Optional[str] = Field(None, description="Employee name")
    reviewer_name: Optional[str] = Field(None, description="Reviewer name")
    hr_approver_name: Optional[str] = Field(None, description="HR approver name")
    
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# List and filter schemas
class HolidayListQuery(BaseModel):
    """Query parameters for holiday list"""
    year: Optional[int] = Field(None, ge=2020, le=2050, description="Filter by year")
    month: Optional[int] = Field(None, ge=1, le=12, description="Filter by month")
    type: Optional[HolidayType] = Field(None, description="Filter by holiday type")
    location_id: Optional[str] = Field(None, description="Filter by location")
    is_active: Optional[bool] = Field(None, description="Filter by active status")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


class LeaveApplicationListQuery(BaseModel):
    """Query parameters for leave application list"""
    employee_id: Optional[str] = Field(None, description="Filter by employee")
    leave_type: Optional[LeaveType] = Field(None, description="Filter by leave type")
    status: Optional[LeaveStatus] = Field(None, description="Filter by status")
    start_date: Optional[date] = Field(None, description="Filter by start date (from)")
    end_date: Optional[date] = Field(None, description="Filter by end date (to)")
    year: Optional[int] = Field(None, ge=2020, le=2050, description="Filter by year")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


class LeaveBalanceListQuery(BaseModel):
    """Query parameters for leave balance list"""
    employee_id: Optional[str] = Field(None, description="Filter by employee")
    leave_type: Optional[LeaveType] = Field(None, description="Filter by leave type")
    year: Optional[int] = Field(None, ge=2020, le=2050, description="Filter by year")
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
    leave_balances: List[LeaveBalanceResponse]


class LeaveStatistics(BaseModel):
    """Leave statistics for organization"""
    total_applications: int = Field(..., description="Total applications")
    pending_applications: int = Field(..., description="Pending applications")
    approved_applications: int = Field(..., description="Approved applications")
    rejected_applications: int = Field(..., description="Rejected applications")
    
    # By leave type
    applications_by_type: Dict[str, int] = Field(..., description="Applications by leave type")
    days_by_type: Dict[str, float] = Field(..., description="Days taken by leave type")
    
    # Recent activity
    recent_applications: List[LeaveApplicationResponse] = Field(..., description="Recent applications")
    
    # Upcoming holidays
    upcoming_holidays: List[HolidayResponse] = Field(..., description="Upcoming holidays")


# Bulk operations schemas
class HolidayBulkCreate(BaseModel):
    """Schema for bulk creating holidays"""
    holidays: List[HolidayCreate] = Field(..., min_items=1, max_items=50)


class LeaveBalanceBulkUpdate(BaseModel):
    """Schema for bulk updating leave balances"""
    updates: List[Dict[str, Any]] = Field(..., min_items=1, max_items=100)
    year: int = Field(..., ge=2020, le=2050)


# Response wrappers
class HolidayListResponse(BaseModel):
    """Response for holiday list"""
    holidays: List[HolidayResponse]
    total: int
    skip: int
    limit: int


class LeaveApplicationListResponse(BaseModel):
    """Response for leave application list"""
    applications: List[LeaveApplicationResponse]
    total: int
    skip: int
    limit: int


class LeaveBalanceListResponse(BaseModel):
    """Response for leave balance list"""
    balances: List[LeaveBalanceResponse]
    total: int
    skip: int
    limit: int