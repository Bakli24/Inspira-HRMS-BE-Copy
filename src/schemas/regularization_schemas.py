"""
Pydantic schemas for regularization workflow API.
"""

from datetime import date, datetime, time
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, validator

from src.models.regularization import RegularizationReason, RegularizationStatus


class RegularizationReasonEnum(str, Enum):
    PERSONAL_EMERGENCY = "PERSONAL_EMERGENCY"
    CHANGE_IN_SHIFT = "CHANGE_IN_SHIFT"
    FORGOT_TO_PUNCH_IN = "FORGOT_TO_PUNCH_IN"
    FORGOT_TO_PUNCH_OUT = "FORGOT_TO_PUNCH_OUT"
    BUSINESS_TRAVEL = "BUSINESS_TRAVEL"
    FULL_DAY_REGULARIZATION = "FULL_DAY_REGULARIZATION"
    CLIENT_HOLIDAY = "CLIENT_HOLIDAY"


class RegularizationStatusEnum(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    REVOKED = "REVOKED"
    REVOKE_PENDING = "REVOKE_PENDING"


class ShiftInfo(BaseModel):
    """Shift information for a specific date"""

    shift_name: Optional[str] = Field(None, description="Name of the shift (e.g., Night, Morning)")
    shift_code: Optional[str] = Field(None, description="Shift code from roster")
    shift_type: Optional[str] = Field(None, description="Type of shift (e.g., NIGHT, REGULAR)")
    start_time: Optional[str] = Field(None, description="Shift start time in HH:MM format")
    end_time: Optional[str] = Field(None, description="Shift end time in HH:MM format")
    duration_hours: Optional[float] = Field(None, description="Shift duration in hours")
    is_overnight: Optional[bool] = Field(None, description="True if shift spans midnight")
    is_end_next_day: Optional[bool] = Field(None, description="True if shift ends on next day")


class EligibleDateInfo(BaseModel):
    """Information about an eligible date for regularization"""

    date: date
    missing_fields: List[str] = Field(
        description="Fields that are missing: 'punch_in', 'punch_out'"
    )
    existing_punch_in: Optional[time] = Field(
        None, description="Existing punch in time if available"
    )
    existing_punch_out: Optional[time] = Field(
        None, description="Existing punch out time if available"
    )
    shift_info: Optional[ShiftInfo] = Field(None, description="Shift information for this date")
    needs_regularization: bool = Field(False, description="True if regularization is actually needed")
    has_existing_request: bool = Field(False, description="True if a request already exists for this date")
    is_roster_updated: bool = Field(True, description="True if roster is updated for this date")
    total_working_hours: Optional[float] = Field(None, description="Total working hours for the day")
    is_low_hours: bool = Field(False, description="True if worked hours are less than 8")


class RegularizationQuotaInfo(BaseModel):
    """Current regularization quota information"""

    payroll_cycle_year: int
    payroll_cycle_month: int
    regularizations_used: int
    regularizations_limit: int
    regularizations_remaining: int
    is_quota_exhausted: bool
    cycle_start_date: date
    cycle_end_date: date
    is_grace_period_active: bool = Field(
        description="True if grace period is active (no quota enforcement until Sept 20, 2025)"
    )
    grace_period_end_date: Optional[date] = Field(
        None, description="Grace period end date (Sept 20, 2025)"
    )
    pending_regularizations: int = Field(
        description="Number of pending regularization requests in current cycle"
    )


class RegularizationEligibilityResponse(BaseModel):
    """Response for regularization eligibility check"""

    eligible_dates: List[EligibleDateInfo]
    quota_info: RegularizationQuotaInfo
    current_date: date


class RegularizationRequestCreate(BaseModel):
    """Schema for creating a new regularization request"""

    regularization_date: date = Field(description="Date for which regularization is requested")
    reason_code: RegularizationReasonEnum = Field(description="Reason for regularization")
    employee_comment: Optional[str] = Field(
        None, max_length=1000, description="Employee's explanation"
    )
    proposed_punch_in: Optional[time] = Field(None, description="Proposed punch in time")
    proposed_punch_out: Optional[time] = Field(None, description="Proposed punch out time")

    @validator("employee_comment")
    def validate_comment(cls, v):
        if v and len(v.strip()) < 10:
            raise ValueError("Employee comment must be at least 10 characters if provided")
        return v.strip() if v else v

    @validator("regularization_date")
    def validate_date(cls, v):
        if v >= date.today():
            raise ValueError("Cannot regularize attendance for today or future dates")
        return v


class RegularizationRequestUpdate(BaseModel):
    """Schema for updating regularization request (manager approval/rejection)"""

    action: str = Field(description="Action to take: 'APPROVE' or 'REJECT'")
    decision_reason: str = Field(
        min_length=1, max_length=1000, description="Manager's mandatory reason for decision"
    )
    approved_punch_in: Optional[time] = Field(None, description="Manager-approved punch in time")
    approved_punch_out: Optional[time] = Field(None, description="Manager-approved punch out time")

    @validator("action")
    def validate_action(cls, v):
        if v.upper() not in ["APPROVE", "REJECT"]:
            raise ValueError("Action must be either APPROVE or REJECT")
        return v.upper()


class EmployeeInfo(BaseModel):
    """Basic employee information"""

    id: UUID
    employee_id: str
    first_name: str
    last_name: str
    email: str


class RegularizationRequestResponse(BaseModel):
    """Response schema for regularization request"""

    id: UUID
    employee_id: UUID
    approver_id: UUID
    regularization_date: date
    reason_code: RegularizationReasonEnum
    employee_comment: Optional[str]
    proposed_punch_in: Optional[time]
    proposed_punch_out: Optional[time]
    status: RegularizationStatusEnum
    decision_reason: Optional[str]
    approved_punch_in: Optional[time]
    approved_punch_out: Optional[time]
    payroll_cycle_year: int
    payroll_cycle_month: int
    created_at: datetime
    submitted_at: datetime
    processed_at: Optional[datetime]

    # Related information
    employee: Optional[EmployeeInfo]
    approver: Optional[EmployeeInfo]


class RegularizationHistoryResponse(BaseModel):
    """Response schema for regularization history"""

    requests: List[RegularizationRequestResponse]
    total_count: int
    page: int
    page_size: int
    has_next: bool


class RegularizationRequestSubmissionResponse(BaseModel):
    """Response after successful submission"""

    request: RegularizationRequestResponse
    message: str
    quota_remaining: int


class RegularizationApprovalResponse(BaseModel):
    """Response after approval/rejection action"""

    request: RegularizationRequestResponse
    message: str
    action_taken: str


class RegularizationErrorResponse(BaseModel):
    """Error response schema"""

    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class RegularizationStatsResponse(BaseModel):
    """Statistics about regularization usage"""

    current_cycle: RegularizationQuotaInfo
    total_requests_this_cycle: int
    pending_requests: int
    approved_requests: int
    rejected_requests: int
    recent_requests: List[RegularizationRequestResponse]


# For manager's pending approval list
class PendingRegularizationForManager(BaseModel):
    """Regularization request in manager's pending list"""

    id: UUID
    employee: EmployeeInfo
    regularization_date: date
    reason_code: RegularizationReasonEnum
    employee_comment: Optional[str]
    proposed_punch_in: Optional[time]
    proposed_punch_out: Optional[time]
    submitted_at: datetime
    days_pending: int
    approval_request_id: Optional[int] = Field(None, description="Internal approval request ID")


class ManagerPendingApprovalsResponse(BaseModel):
    """Manager's pending approvals dashboard"""

    pending_requests: List[PendingRegularizationForManager]
    total_pending: int
    employee_count: int  # Number of unique employees with pending requests


# For HR Admin endpoints
class HRRegularizationFilters(BaseModel):
    """Filters for HR admin regularization requests listing"""

    from_date: Optional[date] = Field(None, description="Filter from this date (inclusive)")
    to_date: Optional[date] = Field(None, description="Filter to this date (inclusive)")
    status: Optional[RegularizationStatusEnum] = Field(None, description="Filter by status")
    employee_email: Optional[str] = Field(None, description="Filter by employee email")
    employee_id: Optional[str] = Field(None, description="Filter by employee ID")
    approver_name: Optional[str] = Field(
        None, description="Filter by approver name (first or last name)"
    )


class HRRegularizationResponse(BaseModel):
    """Regularization request response for HR admin with additional details"""

    id: UUID
    employee_id: UUID
    employee_info: EmployeeInfo
    approver_id: UUID
    approver_info: Optional[EmployeeInfo]
    regularization_date: date
    reason_code: RegularizationReasonEnum
    employee_comment: Optional[str]
    proposed_punch_in: Optional[time]
    proposed_punch_out: Optional[time]
    status: RegularizationStatusEnum
    decision_reason: Optional[str]
    approved_punch_in: Optional[time]
    approved_punch_out: Optional[time]
    payroll_cycle_year: int
    payroll_cycle_month: int
    created_at: datetime
    submitted_at: datetime
    processed_at: Optional[datetime]
    approval_request_id: Optional[int] = Field(None, description="Internal approval request ID")
    requester_id: Optional[UUID] = Field(None, description="ID of user who created this request (for HR-raised requests)")
    requester_info: Optional[EmployeeInfo] = Field(None, description="Info of user who created this request")


class HRAllRegularizationsResponse(BaseModel):
    """Response for HR admin all regularizations endpoint"""

    requests: List[HRRegularizationResponse]
    total_count: int
    page: int
    page_size: int
    has_next: bool
    filters_applied: Dict[str, Any]
