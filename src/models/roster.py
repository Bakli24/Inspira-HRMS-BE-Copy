import enum
import uuid
from datetime import date, datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base

if TYPE_CHECKING:
    from src.models.employee import Employee
    from src.models.location import Location
    from src.models.shift import Shift


class RosterStatus(enum.Enum):
    """Roster submission status"""

    DRAFT = "DRAFT"  # Saved but not submitted
    SUBMITTED = "SUBMITTED"  # Submitted for processing
    PROCESSING = "PROCESSING"  # Being processed
    COMPLETED = "COMPLETED"  # Successfully processed
    FAILED = "FAILED"  # Processing failed
    CANCELLED = "CANCELLED"  # Cancelled by user


class RosterSubmission(Base):
    """
    Roster submission model for tracking roster uploads and their processing status.

    This model manages:
    - Roster file uploads and metadata
    - Processing status and history
    - Validation results and errors
    - Submission tracking for managers/HR
    """

    __tablename__ = "roster_submissions"

    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Submission metadata
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)

    # Date range covered by this roster
    roster_start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    roster_end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # File information
    original_filename: Mapped[str | None] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(500))
    file_size: Mapped[int | None] = mapped_column(Integer)
    total_rows: Mapped[int] = mapped_column(Integer, default=0)
    total_employees: Mapped[int] = mapped_column(Integer, default=0)

    # Processing status
    status: Mapped[RosterStatus] = mapped_column(
        SQLEnum(RosterStatus), nullable=False, default=RosterStatus.DRAFT, index=True
    )

    # Validation and processing results
    validation_errors: Mapped[dict | None] = mapped_column(
        JSON
    )  # Store validation errors as JSON
    processing_logs: Mapped[dict | None] = mapped_column(JSON)  # Store processing logs

    # Statistics
    successful_entries: Mapped[int] = mapped_column(Integer, default=0)
    failed_entries: Mapped[int] = mapped_column(Integer, default=0)

    # Week-off configuration used for this roster
    week_off_config: Mapped[dict | None] = mapped_column(
        JSON
    )  # Store week-off days configuration

    # Submission tracking
    submitted_by_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Processing tracking
    processed_by_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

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

    # Soft delete
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Relationships
    submitted_by: Mapped["Employee"] = relationship(
        "Employee", foreign_keys=[submitted_by_id]
    )
    processed_by: Mapped[Optional["Employee"]] = relationship(
        "Employee", foreign_keys=[processed_by_id]
    )
    roster_entries: Mapped[list["RosterEntry"]] = relationship(
        "RosterEntry", back_populates="roster_submission", cascade="all, delete-orphan"
    )

    # Database indexes for performance
    __table_args__ = (
        Index(
            "ix_roster_submissions_date_range", "roster_start_date", "roster_end_date"
        ),
        Index("ix_roster_submissions_submitter_status", "submitted_by_id", "status"),
        Index("ix_roster_submissions_status_date", "status", "submitted_at"),
        Index("ix_roster_submissions_active_date", "is_active", "submitted_at"),
    )

    def __repr__(self) -> str:
        return f"<RosterSubmission(title='{self.title}', status='{self.status.value}', date_range='{self.roster_start_date} to {self.roster_end_date}')>"

    @property
    def processing_success_rate(self) -> float:
        """Calculate processing success rate as percentage"""
        total = self.successful_entries + self.failed_entries
        if total == 0:
            return 0.0
        return (self.successful_entries / total) * 100

    @property
    def duration_days(self) -> int:
        """Calculate duration of roster in days"""
        return (self.roster_end_date - self.roster_start_date).days + 1


class RosterEntry(Base):
    """
    Individual roster entry model for storing employee shift assignments.

    This model manages:
    - Individual employee shift assignments for specific dates
    - Link to roster submission for tracking
    - Shift and location associations
    - Processing status for each entry
    """

    __tablename__ = "roster_entries"

    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Link to roster submission
    roster_submission_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("roster_submissions.id"),
        nullable=False,
        index=True,
    )

    # Employee and assignment details
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    shift_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("shifts.id"), index=True
    )
    location_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id"), index=True
    )

    # Date and shift assignment
    roster_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift_code: Mapped[str | None] = mapped_column(
        String(20), index=True
    )  # Original shift code from file

    # Original data from the uploaded file
    original_data: Mapped[dict | None] = mapped_column(JSON)  # Store original row data

    # Processing status
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    processing_error: Mapped[str | None] = mapped_column(Text)

    # Effective period for this assignment
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date)  # NULL means ongoing

    # Assignment metadata
    is_week_off: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_holiday: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_manual_override: Mapped[bool] = mapped_column(
        Boolean, default=False
    )  # Manual change after upload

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
    roster_submission: Mapped["RosterSubmission"] = relationship(
        "RosterSubmission", back_populates="roster_entries"
    )
    employee: Mapped["Employee"] = relationship("Employee")
    shift: Mapped[Optional["Shift"]] = relationship("Shift")
    location: Mapped[Optional["Location"]] = relationship("Location")

    # Database indexes for performance
    __table_args__ = (
        Index("ix_roster_entries_employee_date", "employee_id", "roster_date"),
        Index(
            "ix_roster_entries_submission_employee",
            "roster_submission_id",
            "employee_id",
        ),
        Index("ix_roster_entries_date_shift", "roster_date", "shift_id"),
        Index("ix_roster_entries_effective_period", "effective_from", "effective_to"),
        Index("ix_roster_entries_location_date", "location_id", "roster_date"),
        # Unique constraint to prevent duplicate assignments
        Index(
            "ix_roster_entries_unique_assignment",
            "employee_id",
            "roster_date",
            "roster_submission_id",
            unique=True,
        ),
    )

    def __repr__(self) -> str:
        return f"<RosterEntry(employee_id='{self.employee_id}', date='{self.roster_date}', shift='{self.shift_code}')>"

    @property
    def is_current(self) -> bool:
        """Check if this roster entry is currently effective"""
        today = date.today()
        return self.effective_from <= today and (
            self.effective_to is None or self.effective_to >= today
        )


class RosterProcessingLog(Base):
    """
    Detailed processing log for roster submissions.

    This model tracks:
    - Step-by-step processing logs
    - Error details and resolution
    - Performance metrics
    """

    __tablename__ = "roster_processing_logs"

    # Primary identification
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Link to roster submission
    roster_submission_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("roster_submissions.id"),
        nullable=False,
        index=True,
    )

    # Log details
    step: Mapped[str] = mapped_column(
        String(100), nullable=False
    )  # e.g., "validation", "processing", "completion"
    message: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[str] = mapped_column(
        String(20), nullable=False, index=True
    )  # INFO, WARNING, ERROR

    # Additional context
    context_data: Mapped[dict | None] = mapped_column(
        JSON
    )  # Additional context as JSON

    # Timing
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    # Relationships
    roster_submission: Mapped["RosterSubmission"] = relationship("RosterSubmission")

    # Database indexes
    __table_args__ = (
        Index("ix_roster_logs_submission_time", "roster_submission_id", "logged_at"),
        Index("ix_roster_logs_level_time", "level", "logged_at"),
    )

    def __repr__(self) -> str:
        return f"<RosterProcessingLog(step='{self.step}', level='{self.level}', time='{self.logged_at}')>"


# Add reverse relationships to existing models
# These would be added to the respective model files

# In Employee model:
# roster_submissions: Mapped[List["RosterSubmission"]] = relationship("RosterSubmission", foreign_keys="RosterSubmission.submitted_by_id")
# roster_entries: Mapped[List["RosterEntry"]] = relationship("RosterEntry", back_populates="employee")

# In Shift model:
# roster_entries: Mapped[List["RosterEntry"]] = relationship("RosterEntry", back_populates="shift")

# In Location model:
# roster_entries: Mapped[List["RosterEntry"]] = relationship("RosterEntry", back_populates="location")
