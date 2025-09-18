import enum
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text, Time
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


class RegularizationReason(str, enum.Enum):
    PERSONAL_EMERGENCY = "PERSONAL_EMERGENCY"
    CHANGE_IN_SHIFT = "CHANGE_IN_SHIFT"
    FORGOT_TO_PUNCH_IN = "FORGOT_TO_PUNCH_IN"
    FORGOT_TO_PUNCH_OUT = "FORGOT_TO_PUNCH_OUT"
    BUSINESS_TRAVEL = "BUSINESS_TRAVEL"
    FULL_DAY_REGULARIZATION = "FULL_DAY_REGULARIZATION"


class RegularizationStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class RegularizationRequest(Base):
    __tablename__ = "regularization_requests"

    # Primary key
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)

    # Employee who submitted the request
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # Manager who will approve/reject
    approver_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # The date for which regularization is requested
    regularization_date: Mapped[Date] = mapped_column(Date, nullable=False, index=True)

    # Reason for regularization (from predefined enum)
    reason_code: Mapped[RegularizationReason] = mapped_column(String(50), nullable=False)

    # Employee's comment/explanation
    employee_comment: Mapped[str] = mapped_column(Text, nullable=True)

    # Proposed times by employee
    proposed_punch_in: Mapped[Time] = mapped_column(Time, nullable=True)
    proposed_punch_out: Mapped[Time] = mapped_column(Time, nullable=True)

    # Manager's decision
    status: Mapped[RegularizationStatus] = mapped_column(
        String(20), nullable=False, default=RegularizationStatus.PENDING, index=True
    )
    decision_reason: Mapped[str] = mapped_column(Text, nullable=True)  # Manager's mandatory reason

    # Approved times (may differ from proposed)
    approved_punch_in: Mapped[Time] = mapped_column(Time, nullable=True)
    approved_punch_out: Mapped[Time] = mapped_column(Time, nullable=True)

    # Link to approval system
    approval_request_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("approval_requests.id"), nullable=True, index=True
    )

    # Link to the punch record that was created/updated
    punch_record_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("punch_records.punch_id"), nullable=True, index=True
    )

    # Payroll cycle tracking
    payroll_cycle_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payroll_cycle_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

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

    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    employee = relationship(
        "Employee",
        foreign_keys=[employee_id],
        back_populates="regularization_requests_as_employee",
        lazy="selectin",  # Often needed for display and processing
    )
    approver = relationship(
        "Employee",
        foreign_keys=[approver_id],
        back_populates="regularization_requests_as_approver",
        lazy="selectin",  # Often needed for approval workflows
        overlaps="employee",
    )
    approval_request = relationship(
        "ApprovalRequest",
        back_populates="regularization_request",
        lazy="selectin",  # Often needed together
        cascade="save-update",
    )
    punch_record = relationship(
        "PunchRecord",
        back_populates="regularization_request",
        lazy="selectin",  # Often checked for regularization status
        cascade="save-update",
    )

    def __repr__(self):
        return f"<RegularizationRequest(id={self.id}, employee_id={self.employee_id}, date={self.regularization_date}, status={self.status})>"


class RegularizationQuota(Base):
    """Track regularization quota usage per employee per payroll cycle"""

    __tablename__ = "regularization_quotas"

    # Primary key
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid4)

    # Employee
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # Payroll cycle
    payroll_cycle_year: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    payroll_cycle_month: Mapped[int] = mapped_column(Integer, nullable=False, index=True)

    # Quota tracking
    regularizations_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    regularizations_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=7)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    employee = relationship(
        "Employee",
        back_populates="regularization_quotas",
        lazy="selectin",  # Often needed for quota calculations
    )

    def __repr__(self):
        return f"<RegularizationQuota(employee_id={self.employee_id}, cycle={self.payroll_cycle_year}-{self.payroll_cycle_month}, used={self.regularizations_used})>"

    @property
    def regularizations_remaining(self) -> int:
        return max(0, self.regularizations_limit - self.regularizations_used)

    @property
    def is_quota_exhausted(self) -> bool:
        return self.regularizations_used >= self.regularizations_limit
