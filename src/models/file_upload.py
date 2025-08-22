"""
Database models for file upload tracking and audit.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


class UploadedFile(Base):
    """Model to track all uploaded files for audit and management"""

    __tablename__ = "uploaded_files"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # File identification
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True
    )
    file_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )  # SHA-256 hash

    # File metadata
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    relative_path: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )  # shifts, uploads, etc.
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(10), nullable=False)

    # Size information
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    size_mb: Mapped[float] = mapped_column(nullable=False)

    # Upload information
    uploaded_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    # Processing status
    is_valid: Mapped[bool] = mapped_column(Boolean, default=True)
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False)
    processing_status: Mapped[str | None] = mapped_column(
        String(50)
    )  # pending, processing, completed, failed
    processing_error: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
    processed_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # File lifecycle
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    deleted_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    deletion_reason: Mapped[str | None] = mapped_column(Text)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Additional metadata (JSON-like storage for flexible data)
    file_metadata: Mapped[str | None] = mapped_column(
        Text
    )  # JSON string for additional info

    # Relationships
    uploaded_by_user = relationship("Employee", foreign_keys=[uploaded_by])
    processed_by_user = relationship("Employee", foreign_keys=[processed_by])
    deleted_by_user = relationship("Employee", foreign_keys=[deleted_by])

    # Database indexes for performance
    __table_args__ = (
        Index("ix_uploaded_files_category_active", "category", "is_active"),
        Index("ix_uploaded_files_uploaded_by_date", "uploaded_by", "uploaded_at"),
        Index("ix_uploaded_files_processing_status", "processing_status"),
        Index("ix_uploaded_files_hash_category", "file_hash", "category"),
    )

    @property
    def file_exists(self) -> bool:
        """Check if physical file still exists"""
        from pathlib import Path

        return Path(self.file_path).exists()

    @property
    def is_excel_file(self) -> bool:
        """Check if file is an Excel file"""
        return self.file_extension.lower() in [".xlsx", ".xls"]

    @property
    def display_size(self) -> str:
        """Human-readable file size"""
        if self.size_mb >= 1:
            return f"{self.size_mb:.1f} MB"
        else:
            return f"{self.size_bytes / 1024:.1f} KB"

    def __repr__(self):
        return f"<UploadedFile {self.stored_filename} ({self.category}) - {self.display_size}>"


class ShiftScheduleUpload(Base):
    """Model specifically for tracking shift schedule uploads"""

    __tablename__ = "shift_schedule_uploads"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Reference to the uploaded file
    file_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploaded_files.id"), nullable=False
    )

    # Schedule metadata
    schedule_month: Mapped[int | None] = mapped_column(Integer)  # 1-12
    schedule_year: Mapped[int | None] = mapped_column(Integer)  # e.g., 2025
    schedule_period: Mapped[str | None] = mapped_column(
        String(50)
    )  # "May 2025", "2025-05"

    # Processing results
    total_employees: Mapped[int | None] = mapped_column(Integer)
    total_assignments: Mapped[int | None] = mapped_column(Integer)
    successful_assignments: Mapped[int | None] = mapped_column(Integer)
    failed_assignments: Mapped[int | None] = mapped_column(Integer)

    # Validation results
    validation_errors: Mapped[str | None] = mapped_column(Text)  # JSON string of errors
    validation_warnings: Mapped[str | None] = mapped_column(
        Text
    )  # JSON string of warnings

    # Status tracking
    import_status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, processing, completed, failed
    import_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    import_completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    import_error: Mapped[str | None] = mapped_column(Text)

    # User tracking
    uploaded_by: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False
    )
    processed_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    file = relationship("UploadedFile", foreign_keys=[file_id])
    uploaded_by_user = relationship("Employee", foreign_keys=[uploaded_by])
    processed_by_user = relationship("Employee", foreign_keys=[processed_by])

    # Database indexes
    __table_args__ = (
        Index("ix_shift_uploads_period", "schedule_year", "schedule_month"),
        Index("ix_shift_uploads_status", "import_status"),
        Index("ix_shift_uploads_user_date", "uploaded_by", "created_at"),
    )

    @property
    def success_rate(self) -> float:
        """Calculate assignment success rate as percentage"""
        if not self.total_assignments or self.total_assignments == 0:
            return 0.0
        return (self.successful_assignments or 0) / self.total_assignments * 100

    @property
    def is_completed(self) -> bool:
        """Check if import is completed (successfully or with errors)"""
        return self.import_status in ["completed", "failed"]

    @property
    def display_period(self) -> str:
        """Human-readable schedule period"""
        if self.schedule_period:
            return self.schedule_period
        elif self.schedule_year and self.schedule_month:
            months = [
                "Jan",
                "Feb",
                "Mar",
                "Apr",
                "May",
                "Jun",
                "Jul",
                "Aug",
                "Sep",
                "Oct",
                "Nov",
                "Dec",
            ]
            return f"{months[self.schedule_month-1]} {self.schedule_year}"
        else:
            return "Unknown Period"

    def __repr__(self):
        return f"<ShiftScheduleUpload {self.display_period} - {self.import_status}>"
