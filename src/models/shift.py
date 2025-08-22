import uuid
from datetime import datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String, Text, Time
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base

if TYPE_CHECKING:
    from src.models.employee import Employee


class Shift(Base):
    """
    Global shift management model for worldwide operations.

    This model handles shifts across different timezones and supports:
    - Regular shifts (within same day)
    - Night shifts (spanning midnight)
    - Multiple timezone operations
    - Flexible duration-based scheduling
    """

    __tablename__ = "shifts"

    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Shift identification and naming
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    code: Mapped[str | None] = mapped_column(
        String(20), unique=True, index=True
    )  # Short code like "M", "E", "N", "G"
    description: Mapped[str | None] = mapped_column(Text)

    # Shift timing - using TIME for timezone-agnostic scheduling
    start_time: Mapped[time] = mapped_column(Time, nullable=False, index=True)
    duration_hours: Mapped[float] = mapped_column(
        Float, nullable=False
    )  # Duration in hours (e.g., 8.0, 9.5, 12.0)

    # Computed end time (can be null for dynamic calculation)
    end_time: Mapped[time | None] = mapped_column(Time, index=True)

    # Shift characteristics
    is_overnight: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True
    )  # True if shift crosses midnight
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_default: Mapped[bool] = mapped_column(
        Boolean, default=False
    )  # Default shift for new employees

    # Break and meal configuration
    break_duration_minutes: Mapped[int | None] = mapped_column(
        default=0
    )  # Total break time in minutes
    meal_break_duration_minutes: Mapped[int | None] = mapped_column(
        default=0
    )  # Meal break time

    # Shift type categorization
    shift_type: Mapped[str | None] = mapped_column(
        String(50), index=True
    )  # "REGULAR", "NIGHT", "WEEKEND", "FLEXIBLE"

    # Color coding for UI (hex color)
    color_code: Mapped[str | None] = mapped_column(String(7), default="#3498db")

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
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
        "Employee", foreign_keys=[created_by_id]
    )
    updated_by: Mapped[Optional["Employee"]] = relationship(
        "Employee", foreign_keys=[updated_by_id]
    )

    # Future relationships (when we implement shift assignments)
    # employee_shifts: Mapped[List["EmployeeShift"]] = relationship("EmployeeShift", back_populates="shift")

    # Database indexes for performance
    __table_args__ = (
        Index("ix_shifts_timing", "start_time", "duration_hours"),
        Index("ix_shifts_type_active", "shift_type", "is_active"),
        Index("ix_shifts_overnight_active", "is_overnight", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Shift(name='{self.name}', start_time='{self.start_time}', duration={self.duration_hours}h)>"

    @property
    def display_name(self) -> str:
        """Human-readable display name"""
        return f"{self.name} ({self.start_time.strftime('%H:%M')} - {self.calculated_end_time.strftime('%H:%M')})"

    @property
    def calculated_end_time(self) -> time:
        """Calculate end time based on start time and duration"""
        if self.end_time:
            return self.end_time

        # Calculate end time from start time + duration
        start_dt = datetime.combine(datetime.today(), self.start_time)
        end_dt = start_dt + timedelta(hours=self.duration_hours)
        return end_dt.time()

    @property
    def total_work_hours(self) -> float:
        """Calculate actual work hours excluding breaks"""
        break_hours = (self.break_duration_minutes or 0) / 60.0
        meal_hours = (self.meal_break_duration_minutes or 0) / 60.0
        return max(0, self.duration_hours - break_hours - meal_hours)

    @property
    def spans_midnight(self) -> bool:
        """Check if shift spans across midnight"""
        start_dt = datetime.combine(datetime.today(), self.start_time)
        end_dt = start_dt + timedelta(hours=self.duration_hours)
        return end_dt.date() > start_dt.date()

    def is_time_within_shift(self, check_time: time) -> bool:
        """Check if a given time falls within this shift"""
        if not self.spans_midnight:
            # Regular shift within same day
            return self.start_time <= check_time <= self.calculated_end_time
        else:
            # Overnight shift
            return (
                check_time >= self.start_time or check_time <= self.calculated_end_time
            )

    def get_shift_duration_on_date(self, date: datetime.date) -> timedelta:
        """Get the duration of shift that falls on a specific date"""
        if not self.spans_midnight:
            return timedelta(hours=self.duration_hours)

        # For overnight shifts, calculate how much falls on the given date
        start_dt = datetime.combine(date, self.start_time)
        end_dt = start_dt + timedelta(hours=self.duration_hours)

        if end_dt.date() == date:
            # Shift starts and ends on same date
            return timedelta(hours=self.duration_hours)
        else:
            # Shift spans multiple days, return portion on given date
            midnight = datetime.combine(date + timedelta(days=1), time.min)
            return midnight - start_dt


# Add reverse relationship to Employee model (this will be added when we implement employee-shift mapping)
class EmployeeShiftMapping(Base):
    """
    Future model for mapping employees to shifts.
    This is a placeholder for when we implement shift assignments.
    """

    __tablename__ = "employee_shift_mappings"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False
    )
    shift_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shifts.id"), nullable=False
    )

    # Assignment period
    effective_from: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, index=True
    )
    effective_to: Mapped[datetime | None] = mapped_column(DateTime, index=True)

    # Assignment details
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_permanent: Mapped[bool] = mapped_column(
        Boolean, default=True
    )  # Permanent vs temporary assignment

    # Timezone for this assignment (employee's location timezone)
    timezone: Mapped[str | None] = mapped_column(
        String(50), default="UTC"
    )  # IANA timezone identifier

    # Assignment metadata
    assigned_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    notes: Mapped[str | None] = mapped_column(Text)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id])
    shift: Mapped["Shift"] = relationship("Shift")
    assigned_by: Mapped[Optional["Employee"]] = relationship(
        "Employee", foreign_keys=[assigned_by_id]
    )

    # Ensure no overlapping assignments for same employee
    __table_args__ = (
        Index("ix_employee_shift_active", "employee_id", "is_active", "effective_from"),
        Index(
            "ix_employee_shift_period", "employee_id", "effective_from", "effective_to"
        ),
    )

    def __repr__(self) -> str:
        return f"<EmployeeShiftMapping(employee_id='{self.employee_id}', shift='{self.shift.name if self.shift else None}')>"
