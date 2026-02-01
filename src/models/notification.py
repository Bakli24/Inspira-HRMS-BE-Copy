"""Notification models for workflow and system events"""

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base

if TYPE_CHECKING:
    from src.models.employee import Employee


class NotificationType(str, Enum):
    """Types of notifications"""

    ACTION = "ACTION"  # Requires user action
    READ = "READ"  # Information/status update
    INFO = "INFO"  # Informational alert


class NotificationCategory(str, Enum):
    """Categories of notifications"""

    ATTENDANCE_REGULARIZATION = "ATTENDANCE_REGULARIZATION"
    COMP_OFF = "COMP_OFF"
    LEAVE_APPLICATION = "LEAVE_APPLICATION"
    PERFORMANCE_EVALUATION = "PERFORMANCE_EVALUATION"
    REIMBURSEMENT = "REIMBURSEMENT"
    SYSTEM = "SYSTEM"
    HR_ANNOUNCEMENT = "HR_ANNOUNCEMENT"
    SHIFT_MANAGEMENT = "SHIFT_MANAGEMENT"
    ROSTER_UPDATE = "ROSTER_UPDATE"
    SHIFT_REMINDER = "SHIFT_REMINDER"


class NotificationPriority(str, Enum):
    """Priority levels for notifications"""

    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


class RegularizationReason(str, Enum):
    """Predefined reasons for attendance regularization"""

    PERSONAL_EMERGENCY = "PERSONAL_EMERGENCY"
    PLANNED_LEAVE = "PLANNED_LEAVE"
    CHANGE_IN_SHIFT = "CHANGE_IN_SHIFT"
    FORGOT_PUNCH_IN = "FORGOT_PUNCH_IN"
    FORGOT_PUNCH_OUT = "FORGOT_PUNCH_OUT"
    BUSINESS_TRAVEL = "BUSINESS_TRAVEL"


class Notification(Base):
    """
    Unified notification model for all system notifications.

    Supports both action-required and informational notifications
    with comprehensive tracking and metadata.
    """

    __tablename__ = "notifications"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Recipient information
    recipient_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # Notification classification
    notification_type: Mapped[NotificationType] = mapped_column(
        String(10), nullable=False, index=True
    )
    category: Mapped[NotificationCategory] = mapped_column(String(50), nullable=False, index=True)
    priority: Mapped[NotificationPriority] = mapped_column(
        String(10), nullable=False, default=NotificationPriority.NORMAL, index=True
    )

    # Content and presentation
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    action_text: Mapped[str | None] = mapped_column(String(100))  # Button text for actions
    action_url: Mapped[str | None] = mapped_column(String(500))  # Deep link for actions

    # Reference to related entities
    approval_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("approval_requests.id"), index=True
    )
    reference_type: Mapped[str | None] = mapped_column(
        String(50)
    )  # punch_record, leave_application, etc.
    reference_id: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True))

    # Status tracking
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_actioned: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True
    )  # For action notifications
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Expiry and scheduling
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True
    )  # Future delivery

    # Metadata and context
    notification_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSON
    )  # Additional context data
    tags: Mapped[list[str] | None] = mapped_column(JSON)  # Searchable tags

    # Sender information (optional, system notifications may not have sender)
    sender_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), index=True
    )

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    recipient: Mapped["Employee"] = relationship(
        "Employee",
        foreign_keys=[recipient_id],
        back_populates="received_notifications",
        lazy="selectin",  # Often needed to display sender info
    )
    sender: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        foreign_keys=[sender_id],
        back_populates="sent_notifications",
        lazy="selectin",  # Often needed to display sender info
        overlaps="recipient",
    )

    # Database indexes for performance
    __table_args__ = (
        Index("ix_notifications_recipient_unread", "recipient_id", "is_read", "created_at"),
        Index("ix_notifications_recipient_type", "recipient_id", "notification_type", "category"),
        Index("ix_notifications_approval", "approval_request_id", "created_at"),
        Index(
            "ix_notifications_pending_actions", "recipient_id", "notification_type", "is_actioned"
        ),
        Index("ix_notifications_expiry", "expires_at", "is_read"),
        Index("ix_notifications_scheduled", "scheduled_for", "created_at"),
        Index("ix_notifications_reference", "reference_type", "reference_id"),
    )

    def __repr__(self) -> str:
        return f"<Notification(id='{self.id}', recipient_id='{self.recipient_id}', type='{self.notification_type}')>"

    def mark_as_read(self) -> None:
        """Mark notification as read"""
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.now(timezone.utc)

    def mark_as_actioned(self) -> None:
        """Mark action notification as completed"""
        if self.notification_type == NotificationType.ACTION and not self.is_actioned:
            self.is_actioned = True
            self.actioned_at = datetime.now(timezone.utc)

    @property
    def is_expired(self) -> bool:
        """Check if notification has expired"""
        if not self.expires_at:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    @property
    def is_actionable(self) -> bool:
        """Check if notification requires action and is not yet actioned"""
        return (
            self.notification_type == NotificationType.ACTION
            and not self.is_actioned
            and not self.is_expired
        )


class AttendanceRegularizationRequest(Base):
    """
    Model for tracking attendance regularization requests
    with predefined reasons and approval workflow.
    """

    __tablename__ = "attendance_regularization_requests"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Employee and date information
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    punch_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    # Regularization details
    reason: Mapped[RegularizationReason] = mapped_column(String(50), nullable=False, index=True)
    missing_punch_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # PUNCH_IN, PUNCH_OUT, BOTH
    requested_punch_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_punch_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Request context
    description: Mapped[str | None] = mapped_column(Text)
    supporting_documents: Mapped[list[str] | None] = mapped_column(JSON)  # Document URLs/paths

    # Approval workflow (using lightweight approval system)
    approval_request_id: Mapped[int | None] = mapped_column(
        ForeignKey("approval_requests.id"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="DRAFT", index=True
    )  # DRAFT, SUBMITTED, APPROVED, REJECTED, EXPIRED

    # Manager information
    manager_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), index=True
    )
    manager_comments: Mapped[str | None] = mapped_column(Text)
    approved_punch_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_punch_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Related punch record
    punch_record_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("punch_records.punch_id"), index=True
    )

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id])
    manager: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[manager_id])
    # Workflow instance relationship removed - using lightweight approval system

    # Database indexes
    __table_args__ = (
        Index("ix_regularization_employee_date", "employee_id", "punch_date"),
        Index("ix_regularization_status_date", "status", "created_at"),
        Index("ix_regularization_manager", "manager_id", "status"),
        Index("ix_regularization_approval", "approval_request_id"),
    )

    def __repr__(self) -> str:
        return f"<AttendanceRegularizationRequest(id='{self.id}', employee_id='{self.employee_id}', status='{self.status}')>"

    @property
    def reason_display(self) -> str:
        """Human-readable reason text"""
        reason_map = {
            RegularizationReason.PERSONAL_EMERGENCY: "Personal Emergency",
            RegularizationReason.PLANNED_LEAVE: "Planned Leave",
            RegularizationReason.CHANGE_IN_SHIFT: "Change in Shift",
            RegularizationReason.FORGOT_PUNCH_IN: "Forgot to Punch In",
            RegularizationReason.FORGOT_PUNCH_OUT: "Forgot to Punch Out",
            RegularizationReason.BUSINESS_TRAVEL: "Business Travel",
        }
        return reason_map.get(self.reason, str(self.reason))

    @property
    def is_pending_manager_approval(self) -> bool:
        """Check if request is pending manager approval"""
        return self.status == "SUBMITTED" and self.manager_id is not None

    def submit_for_approval(self, manager_id: UUID) -> None:
        """Submit request for manager approval"""
        self.status = "SUBMITTED"
        self.manager_id = manager_id
        self.submitted_at = datetime.now(timezone.utc)
