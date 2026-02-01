"""Pydantic schemas for notification endpoints"""

from datetime import date, datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from src.models.notification import (
    NotificationCategory,
    NotificationPriority,
    NotificationType,
    RegularizationReason,
)


class NotificationResponse(BaseModel):
    """Response model for notifications"""

    id: UUID
    notification_type: NotificationType
    category: NotificationCategory
    priority: NotificationPriority
    title: str
    message: str
    action_text: Optional[str] = None
    action_url: Optional[str] = None
    is_read: bool
    is_actioned: bool
    read_at: Optional[datetime] = None
    actioned_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    metadata: Optional[dict[str, Any]] = None
    tags: Optional[list[str]] = None
    created_at: datetime
    approval_request_id: Optional[int] = None
    reference_type: Optional[str] = None
    reference_id: Optional[UUID] = None
    sender_id: Optional[UUID] = None
    recipient_id: Optional[UUID] = None

    model_config = {"from_attributes": True}


class NotificationCountResponse(BaseModel):
    """Response model for notification counts"""

    total_unread: int
    pending_actions: int


class MissingPunchResponse(BaseModel):
    """Response model for missing punch records"""

    date: date
    punch_record_id: UUID
    missing_types: list[str]  # ["PUNCH_IN", "PUNCH_OUT"]
    existing_punch_in: Optional[datetime] = None
    existing_punch_out: Optional[datetime] = None


class AttendanceRegularizationCreateRequest(BaseModel):
    """Request model for creating attendance regularization"""

    punch_date: date = Field(..., description="Date for which regularization is requested")
    reason: RegularizationReason = Field(..., description="Reason for regularization")
    missing_punch_type: str = Field(
        ..., description="Type of missing punch: PUNCH_IN, PUNCH_OUT, or BOTH"
    )
    requested_punch_in: Optional[datetime] = Field(None, description="Requested punch in time")
    requested_punch_out: Optional[datetime] = Field(None, description="Requested punch out time")
    description: Optional[str] = Field(None, description="Additional description or justification")
    supporting_documents: Optional[list[str]] = Field(
        None, description="List of supporting document URLs"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "punch_date": "2024-01-15",
                "reason": "FORGOT_PUNCH_OUT",
                "missing_punch_type": "PUNCH_OUT",
                "requested_punch_out": "2024-01-15T18:00:00Z",
                "description": "Left office at 6 PM but forgot to punch out due to urgent client call",
                "supporting_documents": [],
            }
        }
    }


class AttendanceRegularizationResponse(BaseModel):
    """Response model for attendance regularization requests"""

    id: UUID
    employee_id: UUID
    punch_date: date
    reason: RegularizationReason
    reason_display: str
    missing_punch_type: str
    requested_punch_in: Optional[datetime] = None
    requested_punch_out: Optional[datetime] = None
    description: Optional[str] = None
    supporting_documents: Optional[list[str]] = None
    status: str
    manager_id: Optional[UUID] = None
    manager_comments: Optional[str] = None
    approved_punch_in: Optional[datetime] = None
    approved_punch_out: Optional[datetime] = None
    punch_record_id: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime
    submitted_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ManagerApprovalRequest(BaseModel):
    """Request model for manager approval actions"""

    approved_punch_in: Optional[datetime] = Field(
        None, description="Manager-approved punch in time"
    )
    approved_punch_out: Optional[datetime] = Field(
        None, description="Manager-approved punch out time"
    )
    comments: Optional[str] = Field(None, description="Manager comments on the decision")

    model_config = {
        "json_schema_extra": {
            "example": {
                "approved_punch_in": "2024-01-15T09:00:00Z",
                "approved_punch_out": "2024-01-15T18:00:00Z",
                "comments": "Approved as requested. Valid business reason provided.",
            }
        }
    }


# Notification creation schemas for internal use


class CreateNotificationRequest(BaseModel):
    """Internal model for creating notifications"""

    recipient_id: UUID
    notification_type: NotificationType
    category: NotificationCategory
    title: str
    message: str
    priority: NotificationPriority = NotificationPriority.NORMAL
    action_text: Optional[str] = None
    action_url: Optional[str] = None
    approval_request_id: Optional[int] = None
    reference_type: Optional[str] = None
    reference_id: Optional[UUID] = None
    sender_id: Optional[UUID] = None
    expires_at: Optional[datetime] = None
    metadata: Optional[dict[str, Any]] = None
    tags: Optional[list[str]] = None


class NotificationTemplateData(BaseModel):
    """Template data for notification creation"""

    employee_name: str
    manager_name: str
    punch_date: str
    reason: str
    missing_punch_type: str
    request_id: str
    comments: Optional[str] = None


# Bulk operation schemas


class BulkNotificationMarkRequest(BaseModel):
    """Request model for bulk marking notifications"""

    notification_ids: list[UUID] = Field(..., description="List of notification IDs to mark")
    mark_as_read: bool = Field(True, description="Whether to mark as read")
    mark_as_actioned: bool = Field(
        False, description="Whether to mark as actioned (for action notifications)"
    )


class BulkNotificationResponse(BaseModel):
    """Response model for bulk operations"""

    success_count: int
    failed_count: int
    failed_ids: list[UUID] = []
    message: str


# Notification preference schemas


class NotificationPreferences(BaseModel):
    """User notification preferences"""

    email_notifications: bool = True
    push_notifications: bool = True
    sms_notifications: bool = False
    workflow_notifications: bool = True
    system_notifications: bool = True
    attendance_alerts: bool = True
    approval_reminders: bool = True
    quiet_hours_start: Optional[str] = None  # "22:00"
    quiet_hours_end: Optional[str] = None  # "08:00"
    weekend_notifications: bool = False


class NotificationPreferencesUpdate(BaseModel):
    """Request model for updating notification preferences"""

    email_notifications: Optional[bool] = None
    push_notifications: Optional[bool] = None
    sms_notifications: Optional[bool] = None
    workflow_notifications: Optional[bool] = None
    system_notifications: Optional[bool] = None
    attendance_alerts: Optional[bool] = None
    approval_reminders: Optional[bool] = None
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None
    weekend_notifications: Optional[bool] = None


# Analytics schemas


class NotificationAnalytics(BaseModel):
    """Notification analytics response"""

    total_sent: int
    total_read: int
    total_actioned: int
    read_rate: float
    action_rate: float
    by_category: dict[str, int]
    by_priority: dict[str, int]
    response_time_avg_hours: Optional[float] = None


class NotificationSummary(BaseModel):
    """Daily/weekly notification summary"""

    date: date
    total_notifications: int
    action_notifications: int
    read_notifications: int
    unread_count: int
    pending_actions: int
    categories: dict[str, int]


# Search and filter schemas


class NotificationSearchFilters(BaseModel):
    """Advanced filters for notification search"""

    notification_type: Optional[NotificationType] = None
    category: Optional[NotificationCategory] = None
    priority: Optional[NotificationPriority] = None
    is_read: Optional[bool] = None
    is_actioned: Optional[bool] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    search_text: Optional[str] = None
    tags: Optional[list[str]] = None
    sender_id: Optional[UUID] = None
    reference_type: Optional[str] = None
