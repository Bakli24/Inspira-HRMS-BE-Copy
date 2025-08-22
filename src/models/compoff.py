from sqlalchemy import Column, Integer, Date, String, ForeignKey, UniqueConstraint, Boolean, Numeric, DateTime, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from src.db.database import Base
from sqlalchemy import Float
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
import uuid

class CompOff(Base):
    __tablename__ = "compoff"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    date = Column(Date, nullable=False)
    reason = Column(String, default="Worked on week off")
    hours_worked = Column(Float, nullable=False)
    credit = Column(Float, nullable=False)
    # leave_type_id = Column(Integer, ForeignKey("leave_types.id"), nullable=False)

    # ✅ Prevent duplicate entries for same employee & date
    __table_args__ = (
        UniqueConstraint('employee_id', 'date', name='uq_compoff_employee_date'),
    )


class CompOffBalance(Base):
    """
    Compensatory off balance tracking model.
    This model tracks:
    - Comp-off credits earned from holiday/weekend/WO shift work
    - Credits redemption and balance
    - Expiry tracking (45-day rule)
    - Automatic calculations
    """
    __tablename__ = "comp_off_balances"
    
    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Employee association
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    
    # Credit details
    earned_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)  # Date of actual work
    credits_earned: Mapped[Decimal] = mapped_column(
        Numeric(3, 1), nullable=False
    )  # 0.5 or 1.0 credits
    credits_used: Mapped[Decimal] = mapped_column(
        Numeric(3, 1), default=Decimal("0.0")
    )
    credits_available: Mapped[Decimal] = mapped_column(
        Numeric(3, 1), nullable=False
    )
    
    # Work details
    hours_worked: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False
    )  # Hours worked on holiday/weekend/WO shift
    was_holiday: Mapped[bool] = mapped_column(Boolean, default=False)
    was_weekend: Mapped[bool] = mapped_column(Boolean, default=False)
    was_wo_shift: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Expiry tracking
    expires_on: Mapped[date] = mapped_column(Date, nullable=False, index=True)  # 45 days from earned_date
    is_expired: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    
    # Reference to source
    source_punch_id: Mapped[Optional[UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("punch_records.punch_id")
    )
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class CompoffCreditRequest(Base):
    """
    Model for tracking compoff credit approval requests.
    Created when employee works on WO shift, weekend, or holiday.
    """
    __tablename__ = "compoff_credit_requests"
    
    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Employee and work details
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    hours_worked: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False
    )
    credit_amount: Mapped[Decimal] = mapped_column(
        Numeric(3, 1), nullable=False
    )  # 0.5 or 1.0 credits
    
    # Work context
    work_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # WEEKEND, HOLIDAY, WO_SHIFT
    reason: Mapped[str] = mapped_column(String(200), default="Worked on week off")
    
    # Approval workflow
    approval_request_id: Mapped[int] = mapped_column(
        ForeignKey("approval_requests.id"), nullable=False, index=True
    )
    
    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", index=True
    )  # PENDING, APPROVED, REJECTED
    
    # Manager information
    approver_id: Mapped[Optional[UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), index=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Reference to source punch
    source_punch_id: Mapped[Optional[UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("punch_records.punch_id"), index=True
    )
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class CompoffAvailRequest(Base):
    """
    Model for tracking compoff avail/redemption requests.
    Created when employee wants to use earned compoff credits.
    """
    __tablename__ = "compoff_avail_requests"
    
    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    
    # Employee and request details
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    credits_requested: Mapped[Decimal] = mapped_column(
        Numeric(3, 1), nullable=False
    )
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Approval workflow
    approval_request_id: Mapped[int] = mapped_column(
        ForeignKey("approval_requests.id"), nullable=False, index=True
    )
    
    # Status tracking
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", index=True
    )  # PENDING, APPROVED, REJECTED
    
    # Manager information
    approver_id: Mapped[Optional[UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), index=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[Optional[str]] = mapped_column(String(500))
    
    # Balance references - track which credits are being used
    balance_ids_used: Mapped[Optional[list[str]]] = mapped_column(JSON)  # List of CompOffBalance IDs
    
    # Audit fields  
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    
    # Validation properties
    @property
    def total_days(self) -> int:
        """Calculate total days requested"""
        return (self.end_date - self.start_date).days + 1
    
    @property
    def is_valid_date_range(self) -> bool:
        """Validate that end_date >= start_date"""
        return self.end_date >= self.start_date