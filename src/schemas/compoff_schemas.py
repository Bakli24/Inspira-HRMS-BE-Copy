"""
Pydantic schemas for compoff workflow system
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator, validator

# ===== Enums =====


class ApprovalStatusEnum(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"


class WorkTypeEnum(str, Enum):
    WEEKEND = "WEEKEND"
    HOLIDAY = "HOLIDAY"
    WO_SHIFT = "WO_SHIFT"
    HR_CREDIT = "HR_CREDIT"


# ===== Legacy/Existing Schemas (kept for compatibility) =====


class CompOffCreate(BaseModel):
    person_id: UUID
    punch_in: datetime
    punch_out: datetime


class CompOffWorkflowResponse(BaseModel):
    id: int
    name: str
    description: str
    approval_type: str
    model_name: str
    model_config = ConfigDict(from_attributes=True)


class AvailCompOffRequest(BaseModel):
    person_id: UUID
    start_date: date
    end_date: date
    reason: str


class ApprovalStatusUpdate(BaseModel):
    approval_request_id: int
    new_status: ApprovalStatusEnum


class ApprovalRequestResponse(BaseModel):
    id: int
    workflow_id: int
    requester_id: UUID
    entity_type: str
    current_step: int
    status: str
    model_config = ConfigDict(from_attributes=True)


# ===== New Request Schemas =====


class CompoffAvailRequestCreate(BaseModel):
    """Schema for creating a new compoff avail request"""

    start_date: date = Field(..., description="Start date for compoff leave")
    end_date: date = Field(..., description="End date for compoff leave")
    credits_requested: Decimal = Field(
        ...,
        description="Number of credits to use (in increments of 0.5, e.g., 0.5, 1.0, 1.5, 2.0, etc.)",
    )
    reason: str = Field(..., min_length=10, max_length=500, description="Reason for taking compoff")

    @validator("end_date")
    def validate_date_range(cls, v, values):
        if "start_date" in values and v < values["start_date"]:
            raise ValueError("end_date must be >= start_date")
        return v

    @validator("credits_requested")
    def validate_credits(cls, v):
        if v <= 0:
            raise ValueError("credits_requested must be greater than 0")
        if v % Decimal("0.5") != 0:
            raise ValueError(
                "credits_requested must be in increments of 0.5 (e.g., 0.5, 1.0, 1.5, 2.0, etc.)"
            )
        return v


class CompoffBalanceQuery(BaseModel):
    """Schema for querying compoff balance"""

    employee_id: Optional[UUID] = None
    include_expired: bool = False
    include_used: bool = False


# ===== Response Schemas =====


class CompoffBalanceResponse(BaseModel):
    """Schema for compoff balance response"""

    id: UUID
    employee_id: UUID
    earned_date: date
    work_date: date
    credits_earned: Decimal
    credits_used: Decimal
    credits_available: Decimal
    hours_worked: Decimal
    was_holiday: bool
    was_weekend: bool
    was_wo_shift: bool
    expires_on: date
    is_expired: bool
    is_active: bool
    source_punch_id: Optional[UUID] = None

    model_config = ConfigDict(from_attributes=True)


class CompoffCreditRequestResponse(BaseModel):
    """Schema for compoff credit request response"""

    id: UUID
    employee_id: UUID
    work_date: date
    hours_worked: float  # Convert Decimal to float for JSON serialization
    credit_amount: float  # Convert Decimal to float for JSON serialization
    work_type: str
    reason: str
    approval_request_id: int
    status: str
    approver_id: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    source_punch_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def convert_decimals_to_float(cls, values):
        """Convert Decimal fields to float for proper JSON serialization"""
        if hasattr(values, "hours_worked") and values.hours_worked is not None:
            values.hours_worked = float(values.hours_worked)
        if hasattr(values, "credit_amount") and values.credit_amount is not None:
            values.credit_amount = float(values.credit_amount)
        return values


class CompoffAvailRequestResponse(BaseModel):
    """Schema for compoff avail request response"""

    id: UUID
    employee_id: UUID
    start_date: date
    end_date: date
    credits_requested: Decimal
    reason: str
    approval_request_id: int
    status: str
    approver_id: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    balance_ids_used: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime

    @property
    def total_days(self) -> int:
        """Calculate total days requested"""
        return (self.end_date - self.start_date).days + 1

    model_config = ConfigDict(from_attributes=True)


class CompoffBalanceSummary(BaseModel):
    """Schema for employee compoff balance summary"""

    employee_id: UUID
    total_credits_earned: Decimal = Field(default=Decimal("0.0"))
    total_credits_used: Decimal = Field(default=Decimal("0.0"))
    total_credits_available: Decimal = Field(default=Decimal("0.0"))
    credits_expiring_soon: Decimal = Field(default=Decimal("0.0"))  # Within 7 days
    credits_expired: Decimal = Field(default=Decimal("0.0"))
    oldest_credit_date: Optional[date] = None
    latest_credit_date: Optional[date] = None
    pending_credit_requests: int = Field(default=0)
    pending_avail_requests: int = Field(default=0)


class CompoffWorkflowStatus(BaseModel):
    """Schema for compoff workflow status"""

    type: str  # "CREDIT" or "AVAIL"
    request_id: UUID
    approval_request_id: int
    status: str
    created_at: datetime
    requester_name: Optional[str] = None
    approver_name: Optional[str] = None
    work_date: Optional[date] = None  # For credit requests
    start_date: Optional[date] = None  # For avail requests
    end_date: Optional[date] = None  # For avail requests
    credits_amount: Decimal
    reason: Optional[str] = None


# ===== Manager/Admin Schemas =====


class CompoffManagerDashboard(BaseModel):
    """Schema for manager dashboard showing pending approvals"""

    pending_credit_requests: List[CompoffCreditRequestResponse] = Field(default_factory=list)
    pending_avail_requests: List[CompoffAvailRequestResponse] = Field(default_factory=list)
    total_pending: int = Field(default=0)


class CompoffApprovalAction(BaseModel):
    """Schema for approval actions"""

    approval_request_id: int
    action: str = Field(..., pattern="^(APPROVE|REJECT)$")
    comments: Optional[str] = None

    @validator("comments")
    def validate_comments_on_reject(cls, v, values):
        if values.get("action") == "REJECT" and not v:
            raise ValueError("Comments are mandatory when rejecting")
        return v


class CompoffBulkActionRequest(BaseModel):
    """Schema for bulk approval/rejection of comp-off requests"""

    approval_request_ids: List[int]
    status: ApprovalStatusEnum
    reason: Optional[str] = Field("Approved", description="Optional reason for the bulk action")

    @validator("reason")
    def validate_reason_length(cls, v):
        if v is not None and len(v) < 1:
            raise ValueError("Reason must be at least 1 character if provided")
        return v


# ===== Validation Schemas =====


class CompoffValidationResult(BaseModel):
    """Schema for compoff validation results"""

    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    available_balance: Decimal = Field(default=Decimal("0.0"))
    earliest_earned_date: Optional[date] = None
    expiry_details: Optional[str] = None


class CompoffEligibilityCheck(BaseModel):
    """Schema for checking compoff eligibility"""

    employee_id: UUID
    work_date: date
    hours_worked: Decimal
    work_type: str  # WEEKEND, HOLIDAY, WO_SHIFT


class CompoffEligibilityResponse(BaseModel):
    """Schema for compoff eligibility response"""

    is_eligible: bool
    credit_amount: Decimal
    work_type: str
    reasons: List[str] = Field(default_factory=list)
    existing_credit_request: Optional[UUID] = None


# ===== Manager Request Tracking Schemas =====


class ManagerCompoffRequestFilter(BaseModel):
    """Schema for filtering comp-off requests for managers"""

    approver_id: Optional[UUID] = Field(None, description="Filter by approver employee ID (exact match). Defaults to current user's ID if not provided")
    status: Optional[str] = Field(None, description="Filter by status (PENDING, APPROVED, REJECTED)")
    employee_name: Optional[str] = Field(None, description="Filter by employee name (partial match)")
    request_type: Optional[str] = Field(None, description="Filter by request type (CREDIT, AVAIL, or ALL)", pattern="^(CREDIT|AVAIL|ALL)$")
    date_from: Optional[date] = Field(None, description="Filter requests from this date")
    date_to: Optional[date] = Field(None, description="Filter requests to this date")
    limit: Optional[int] = Field(50, ge=1, le=200, description="Maximum number of records to return")
    offset: Optional[int] = Field(0, ge=0, description="Number of records to skip")


class CompoffRequestWithApprover(BaseModel):
    """Combined schema for both credit and avail requests with approver information"""

    request_id: UUID
    request_type: str  # CREDIT or AVAIL
    employee_id: UUID
    employee_name: str
    employee_id_display: str  # Employee ID like IEIPL2573

    # Common fields
    status: str
    created_at: datetime
    approval_request_id: int

    # Credit request specific fields
    work_date: Optional[date] = None
    hours_worked: Optional[float] = None
    credit_amount: Optional[float] = None
    work_type: Optional[str] = None

    # Avail request specific fields
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    credits_requested: Optional[float] = None
    total_days: Optional[int] = None

    # Common fields
    reason: str

    # Approver information
    approver_id: Optional[UUID] = None
    approver_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    updated_at: Optional[datetime] = None
    request_data: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ManagerCompoffRequestsResponse(BaseModel):
    """Response schema for manager comp-off requests endpoint"""

    total_count: int
    credit_requests: List[CompoffRequestWithApprover] = Field(default_factory=list)
    avail_requests: List[CompoffRequestWithApprover] = Field(default_factory=list)
    combined_requests: List[CompoffRequestWithApprover] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)


# ===== HR Direct Addition Schemas =====


class HRCompoffCreditCreate(BaseModel):
    """Schema for HR direct comp-off credit addition"""

    employee_id: UUID
    employee_name: Optional[str] = Field(
        None, description="Employee name (optional for validation)"
    )
    credits: Decimal = Field(
        ..., ge=0.5, le=1.0, description="Comp-off credits to add (0.5 or 1.0)"
    )
    work_date: Optional[date] = Field(
        None, description="Date when the work was performed (optional for HR credits)"
    )
    work_type: WorkTypeEnum = Field(WorkTypeEnum.HR_CREDIT, description="Type of work")
    hours_worked: Optional[Decimal] = Field(
        None, ge=0, le=24, description="Hours worked (optional)"
    )
    reason: str = Field(
        ..., min_length=10, max_length=500, description="Reason for comp-off addition"
    )

    @validator("credits")
    def validate_credits(cls, v):
        if v not in [Decimal("0.5"), Decimal("1.0")]:
            raise ValueError("Credits must be 0.5 or 1.0")
        return v

    @validator("hours_worked")
    def validate_hours(cls, v):
        if v is not None and (v < 0 or v > 24):
            raise ValueError("Hours worked must be between 0 and 24")
        return v

    @validator("work_date")
    def validate_work_date(cls, v):
        if v is not None and v > date.today():
            raise ValueError("Work date cannot be in the future")
        return v


class HRCompoffCreditResponse(BaseModel):
    """Schema for HR comp-off credit addition response"""

    id: UUID
    employee_id: UUID
    employee_name: str
    credits_added: Decimal
    work_date: date
    work_type: str
    hours_worked: Decimal
    reason: str
    expires_on: date
    added_by_hr_id: UUID
    added_by_hr_name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
