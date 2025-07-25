from datetime import datetime, date, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime, Date, Text, ForeignKey, Enum as SQLEnum, Index
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid
import enum

from src.db.database import Base

if TYPE_CHECKING:
    from src.models.employee import Employee
    from src.models.location import Location


class HolidayType(enum.Enum):
    """Holiday type enumeration"""
    ALL = "ALL"          # Mandatory for all employees
    OPTIONAL = "OPTIONAL"  # Optional/Floating holiday


class LeaveType(enum.Enum):
    """Leave type enumeration"""
    ANNUAL = "ANNUAL"           # Annual leave
    SICK = "SICK"              # Sick leave
    MATERNITY = "MATERNITY"    # Maternity leave
    PATERNITY = "PATERNITY"    # Paternity leave
    EMERGENCY = "EMERGENCY"    # Emergency leave
    UNPAID = "UNPAID"          # Unpaid leave
    COMP_OFF = "COMP_OFF"      # Compensatory off
    OTHER = "OTHER"            # Other types


class LeaveStatus(enum.Enum):
    """Leave application status"""
    PENDING = "PENDING"        # Awaiting approval
    APPROVED = "APPROVED"      # Approved by manager/HR
    REJECTED = "REJECTED"      # Rejected
    CANCELLED = "CANCELLED"    # Cancelled by employee
    WITHDRAWN = "WITHDRAWN"    # Withdrawn by employee


class Holiday(Base):
    """
    Holiday management model for organization-wide and location-specific holidays.
    
    This model manages:
    - Public holidays (national, regional, local)
    - Optional/floating holidays
    - Location-specific holidays
    - Company-wide holidays
    """
    __tablename__ = "holidays"

    # Primary identification
    holiday_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Holiday details
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text)
    
    # Holiday date
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    
    # Holiday type
    type: Mapped[HolidayType] = mapped_column(SQLEnum(HolidayType), nullable=False, default=HolidayType.ALL, index=True)
    
    # Location association (NULL means company-wide)
    location_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("locations.id"), index=True)
    
    # Holiday properties
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)  # For annual recurring holidays
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    created_by_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    updated_by_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    location: Mapped[Optional["Location"]] = relationship("Location", back_populates="holidays")
    created_by: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[created_by_id])
    updated_by: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[updated_by_id])
    
    # Database indexes for performance
    __table_args__ = (
        Index('ix_holidays_date_location', 'holiday_date', 'location_id'),
        Index('ix_holidays_type_active', 'type', 'is_active'),
        Index('ix_holidays_date_active', 'holiday_date', 'is_active'),
    )
    
    def __repr__(self) -> str:
        return f"<Holiday(name='{self.name}', date='{self.holiday_date}', type='{self.type.value}')>"


class LeaveBalance(Base):
    """
    Employee leave balance tracking model.
    
    This model tracks:
    - Annual leave entitlements and balances
    - Different types of leave balances
    - Carry-forward policies
    - Year-wise balance tracking
    """
    __tablename__ = "leave_balances"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Employee association
    employee_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    
    # Leave type
    leave_type: Mapped[LeaveType] = mapped_column(SQLEnum(LeaveType), nullable=False, index=True)
    
    # Balance tracking
    year: Mapped[int] = mapped_column(nullable=False, index=True)  # Calendar year
    total_entitled: Mapped[float] = mapped_column(default=0.0)  # Total entitled days for the year
    used: Mapped[float] = mapped_column(default=0.0)  # Days used
    available: Mapped[float] = mapped_column(default=0.0)  # Available days (entitled - used + carried)
    carried_forward: Mapped[float] = mapped_column(default=0.0)  # Days carried from previous year
    
    # Balance properties
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", back_populates="leave_balances")
    
    # Database constraints
    __table_args__ = (
        Index('ix_leave_balances_employee_year', 'employee_id', 'year'),
        Index('ix_leave_balances_type_year', 'leave_type', 'year'),
        # Unique constraint: one balance record per employee, leave type, and year
        Index('ix_leave_balances_unique', 'employee_id', 'leave_type', 'year', unique=True),
    )
    
    def __repr__(self) -> str:
        return f"<LeaveBalance(employee_id='{self.employee_id}', type='{self.leave_type.value}', year={self.year}, available={self.available})>"


class LeaveApplication(Base):
    """
    Employee leave application model.
    
    This model manages:
    - Leave applications with approval workflow
    - Different types of leave requests
    - Approval hierarchy and status tracking
    - Leave duration calculation
    """
    __tablename__ = "leave_applications"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Employee association
    employee_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    
    # Leave details
    leave_type: Mapped[LeaveType] = mapped_column(SQLEnum(LeaveType), nullable=False, index=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    
    # Leave duration
    total_days: Mapped[float] = mapped_column(nullable=False)  # Total leave days (including weekends/holidays if applicable)
    working_days: Mapped[float] = mapped_column(nullable=False)  # Actual working days affected
    
    # Application details
    reason: Mapped[Optional[str]] = mapped_column(Text)
    emergency_contact: Mapped[Optional[str]] = mapped_column(String(255))
    supporting_documents: Mapped[Optional[str]] = mapped_column(Text)  # JSON array of document paths
    
    # Approval workflow
    status: Mapped[LeaveStatus] = mapped_column(SQLEnum(LeaveStatus), nullable=False, default=LeaveStatus.PENDING, index=True)
    applied_on: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Approval details
    reviewed_by_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    reviewed_on: Mapped[Optional[datetime]] = mapped_column(DateTime)
    reviewer_comments: Mapped[Optional[str]] = mapped_column(Text)
    
    # HR approval (for certain leave types)
    hr_approved_by_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    hr_approved_on: Mapped[Optional[datetime]] = mapped_column(DateTime)
    hr_comments: Mapped[Optional[str]] = mapped_column(Text)
    
    # Application properties
    is_half_day: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id], overlaps="leave_applications")
    reviewed_by: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[reviewed_by_id])
    hr_approved_by: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[hr_approved_by_id])
    
    # Database indexes for performance
    __table_args__ = (
        Index('ix_leave_applications_employee_dates', 'employee_id', 'start_date', 'end_date'),
        Index('ix_leave_applications_status_date', 'status', 'applied_on'),
        Index('ix_leave_applications_type_status', 'leave_type', 'status'),
        Index('ix_leave_applications_date_range', 'start_date', 'end_date'),
    )
    
    def __repr__(self) -> str:
        return f"<LeaveApplication(employee_id='{self.employee_id}', type='{self.leave_type.value}', dates='{self.start_date} to {self.end_date}', status='{self.status.value}')>"
    
    @property
    def is_pending(self) -> bool:
        """Check if application is pending approval"""
        return self.status == LeaveStatus.PENDING
    
    @property
    def is_approved(self) -> bool:
        """Check if application is approved"""
        return self.status == LeaveStatus.APPROVED
    
    @property
    def duration_text(self) -> str:
        """Human-readable duration text"""
        if self.working_days == 1 and self.is_half_day:
            return "Half Day"
        elif self.working_days == 1:
            return "1 Day"
        else:
            return f"{self.working_days} Days"


# Add reverse relationships to existing models
# These would be added to the respective model files

# In Employee model:
# leave_balances: Mapped[List["LeaveBalance"]] = relationship("LeaveBalance", back_populates="employee")
# leave_applications: Mapped[List["LeaveApplication"]] = relationship("LeaveApplication", foreign_keys="LeaveApplication.employee_id")

# In Location model:
# holidays: Mapped[List["Holiday"]] = relationship("Holiday", back_populates="location")