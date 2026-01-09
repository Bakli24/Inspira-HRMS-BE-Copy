import enum
import uuid
from datetime import UTC, date, datetime, timezone
from typing import TYPE_CHECKING, List, Optional  # Added List import

from sqlalchemy import Integer  # Added Integer import
from sqlalchemy import Boolean, Date, DateTime
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID  # Added ARRAY import
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base

if TYPE_CHECKING:
    from src.models.employee import Employee

    # from src.models.location import Location # Removed Location import


class HolidayType(enum.Enum):
    """Holiday type enumeration"""

    FIXED = "FIXED"  # Compulsory holiday
    OPTIONAL = "OPTIONAL"  # Floating/Optional holiday


class HolidayCategory(enum.Enum):
    """Holiday category enumeration"""

    NH = "NH"  # National Holiday
    PH = "PH"  # Public Holiday


class LeaveStatus(enum.Enum):
    """Leave application status"""

    PENDING = "PENDING"  # Awaiting approval
    APPROVED = "APPROVED"  # Approved by manager/HR
    REJECTED = "REJECTED"  # Rejected
    CANCELLED = "CANCELLED"  # Cancelled by employee
    WITHDRAWN = "WITHDRAWN"  # Withdrawn by employee


class LeaveType(Base):
    """
    Leave Type model for managing different categories of leaves.
    This model replaces the LeaveType enum with a database table.
    """

    __tablename__ = "leave_types"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)

    # Relationships
    leave_applications: Mapped[List["LeaveApplication"]] = relationship(
        "LeaveApplication", back_populates="leave_type_obj"
    )
    leave_balances: Mapped[List["LeaveBalance"]] = relationship(
        "LeaveBalance", back_populates="leave_type_obj"
    )

    def __repr__(self) -> str:
        return f"<LeaveType(id='{self.id}', name='{self.name}')>"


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
    holiday_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Holiday details
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)

    # Holiday date
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Holiday type (Fixed/Optional)
    type: Mapped[HolidayType] = mapped_column(
        SQLEnum(HolidayType), nullable=False, default=HolidayType.FIXED, index=True
    )

    # Holiday category (NH/PH)
    category: Mapped[HolidayCategory] = mapped_column(
        SQLEnum(HolidayCategory), nullable=False, default=HolidayCategory.PH, index=True
    )

    # State association (list of varchar)
    state: Mapped[List[str]] = mapped_column(ARRAY(String), nullable=False, default=[])

    # Holiday properties
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_recurring: Mapped[bool] = mapped_column(
        Boolean, default=False
    )  # For annual recurring holidays

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False,
    )
    created_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    updated_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # Relationships
    created_by: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        foreign_keys=[created_by_id],
        lazy="select",  # Rarely needed
        # Note: No back_populates as Employee doesn't track created_holidays
    )
    updated_by: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        foreign_keys=[updated_by_id],
        lazy="select",  # Rarely needed
        overlaps="created_by",
        # Note: No back_populates as Employee doesn't track updated_holidays
    )

    # Database indexes for performance
    __table_args__ = (
        Index("ix_holidays_date_state", "holiday_date", "state"),  # New index for state
        Index("ix_holidays_type_active", "type", "is_active"),
        Index("ix_holidays_date_active", "holiday_date", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Holiday(name='{self.name}', date='{self.holiday_date}', type='{self.type.value}', state='{self.state}')>"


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
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # Leave type
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leave_types.id"), nullable=False, index=True
    )

    # Balance tracking
    year: Mapped[int] = mapped_column(nullable=False, index=True)  # Calendar year
    total_entitled: Mapped[float] = mapped_column(default=0.0)  # Total entitled days for the year
    used: Mapped[float] = mapped_column(default=0.0)  # Days used
    available: Mapped[float] = mapped_column(
        default=0.0
    )  # Available days (entitled - used + carried)
    carried_forward: Mapped[float] = mapped_column(default=0.0)  # Days carried from previous year

    # Balance properties
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False,
    )

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", back_populates="leave_balances")
    leave_type_obj: Mapped["LeaveType"] = relationship("LeaveType", back_populates="leave_balances")

    # Database constraints
    __table_args__ = (
        Index("ix_leave_balances_employee_year", "employee_id", "year"),
        Index("ix_leave_balances_type_year", "leave_type_id", "year"),  # Updated index
        # Unique constraint: one balance record per employee, leave type, and year
        Index(
            "ix_leave_balances_unique",
            "employee_id",
            "leave_type_id",
            "year",
            unique=True,  # Updated index
        ),
    )

    def __repr__(self) -> str:
        return f"<LeaveBalance(employee_id='{self.employee_id}', type_id='{self.leave_type_id}', year={self.year}, available={self.available})>"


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

    # Oracle's unique identifier for absence entry
    oracle_person_absence_entry_id: Mapped[str | None] = mapped_column(
        String(255), unique=True, index=True, nullable=True
    )

    # Employee association
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # Leave details
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("leave_types.id"), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # Leave duration
    total_days: Mapped[float] = mapped_column(
        nullable=False
    )  # Total leave days (including weekends/holidays if applicable)
    working_days: Mapped[float] = mapped_column(nullable=False)  # Actual working days affected
    duration: Mapped[float | None] = mapped_column(nullable=True)  # Oracle duration field (0.5 for half-day, 1.0 for full-day)

    # Application details
    reason: Mapped[str | None] = mapped_column(Text)
    emergency_contact: Mapped[str | None] = mapped_column(String(255))
    supporting_documents: Mapped[str | None] = mapped_column(Text)  # JSON array of document paths

    # Approval workflow
    status: Mapped[LeaveStatus] = mapped_column(
        SQLEnum(LeaveStatus), nullable=False, default=LeaveStatus.PENDING, index=True
    )
    applied_on: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )

    # Approval details
    reviewed_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    reviewed_on: Mapped[datetime | None] = mapped_column(DateTime)
    reviewer_comments: Mapped[str | None] = mapped_column(Text)

    # HR approval (for certain leave types)
    hr_approved_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    hr_approved_on: Mapped[datetime | None] = mapped_column(DateTime)
    hr_comments: Mapped[str | None] = mapped_column(Text)

    # Application properties
    is_half_day: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        nullable=False,
    )

    # Relationships
    employee: Mapped["Employee"] = relationship(
        "Employee",
        foreign_keys=[employee_id],
        back_populates="leave_applications",
        lazy="selectin",  # Often needed for leave processing
        overlaps="leave_balances",
    )
    leave_type_obj: Mapped["LeaveType"] = relationship(
        "LeaveType", back_populates="leave_applications"
    )
    reviewed_by: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        foreign_keys=[reviewed_by_id],
        lazy="selectin",  # Often needed for approval display
        overlaps="employee,hr_approved_by",
        # Note: No back_populates as Employee doesn't track reviewed_leaves
    )
    hr_approved_by: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        foreign_keys=[hr_approved_by_id],
        lazy="selectin",  # Often needed for approval display
        overlaps="employee,reviewed_by",
        # Note: No back_populates as Employee doesn't track hr_approved_leaves
    )

    # Database indexes for performance
    __table_args__ = (
        Index(
            "ix_leave_applications_employee_dates",
            "employee_id",
            "start_date",
            "end_date",
        ),
        Index("ix_leave_applications_status_date", "status", "applied_on"),
        Index("ix_leave_applications_type_status", "leave_type_id", "status"),  # Updated index
        Index("ix_leave_applications_date_range", "start_date", "end_date"),
        # The unique=True on the mapped_column will create the index automatically
    )

    def __repr__(self) -> str:
        return f"<LeaveApplication(employee_id='{self.employee_id}', type_id='{self.leave_type_id}', dates='{self.start_date} to {self.end_date}', status='{self.status.value}', oracle_id='{self.oracle_person_absence_entry_id}')>"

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