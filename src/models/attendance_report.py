"""Attendance reporting models for comprehensive HRMS reporting system"""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


class AttendanceType(str, Enum):
    """Standard attendance type codes"""

    PRESENT = "P"  # Present (Full Day)
    ABSENT = "A"  # Absent
    HALF_DAY_PRESENT = "0.5P/0.5A"  # Half Day Present
    APPROVED_LEAVE = "L"  # Approved Leave
    PUBLIC_HOLIDAY = "PH"  # Public Holiday
    GAZETTED_HOLIDAY = "GH"  # Gazetted Holiday (Historical)
    WEEKLY_OFF = "WO"  # Weekly Off
    COMPENSATORY_OFF = "CO"  # Compensatory Off
    NATIONAL_HOLIDAY = "NH"  # National Holiday


class AttendanceTypeMaster(Base):
    """Master data for attendance type definitions"""

    __tablename__ = "attendance_types"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Attendance type configuration
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text)

    # Business rules
    is_payable: Mapped[bool] = mapped_column(Boolean, default=True)
    affects_present_count: Mapped[bool] = mapped_column(Boolean, default=True)
    fraction: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("1.0"))

    # Display configuration
    color_code: Mapped[str | None] = mapped_column(String(7))
    display_order: Mapped[int] = mapped_column(default=0)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class AttendanceRemarks(Base):
    """Monthly remarks for employees"""

    __tablename__ = "attendance_remarks"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Employee and period
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )
    month: Mapped[int] = mapped_column(nullable=False, index=True)
    year: Mapped[int] = mapped_column(nullable=False, index=True)

    # Remarks content
    remarks: Mapped[str | None] = mapped_column(Text)

    # Audit fields
    modified_by_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_attendance_remarks_employee_period", "employee_id", "month", "year", unique=True),
    )

    # Relationships
    employee = relationship("Employee", foreign_keys=[employee_id])
    modified_by = relationship("Employee", foreign_keys=[modified_by_id])


class PayrollPeriod:
    """Utility class for payroll period calculations (21st to 20th)"""

    @staticmethod
    def get_payroll_period(month: int, year: int) -> tuple[date, date]:
        """Get payroll period start and end dates"""

        # Payroll period: 21st of previous month to 20th of current month
        if month == 0:  # January
            prev_month = 11  # December
            prev_year = year - 1
        else:
            prev_month = month - 1
            prev_year = year

        start_date = date(prev_year, prev_month + 1, 21)
        end_date = date(year, month + 1, 20)

        return start_date, end_date

    @staticmethod
    def get_total_days(month: int, year: int) -> int:
        """Get total days in payroll period"""
        start_date, end_date = PayrollPeriod.get_payroll_period(month, year)
        return (end_date - start_date).days + 1


# Default attendance types configuration
DEFAULT_ATTENDANCE_TYPES = [
    {
        "code": "P",
        "label": "Present (Full Day)",
        "description": "Employee was present for full working day",
        "is_payable": True,
        "affects_present_count": True,
        "fraction": Decimal("1.0"),
        "color_code": "#28a745",
        "display_order": 1,
    },
    {
        "code": "A",
        "label": "Absent",
        "description": "Employee was absent",
        "is_payable": False,
        "affects_present_count": False,
        "fraction": Decimal("0.0"),
        "color_code": "#dc3545",
        "display_order": 2,
    },
    {
        "code": "0.5P/0.5A",
        "label": "Half Day Present",
        "description": "Half day present, half day absent",
        "is_payable": True,
        "affects_present_count": True,
        "fraction": Decimal("0.5"),
        "color_code": "#ffc107",
        "display_order": 3,
    },
    {
        "code": "L",
        "label": "Approved Leave",
        "description": "Employee on approved leave",
        "is_payable": True,
        "affects_present_count": False,
        "fraction": Decimal("1.0"),
        "color_code": "#17a2b8",
        "display_order": 4,
    },
    {
        "code": "PH",
        "label": "Public Holiday",
        "description": "Public holiday",
        "is_payable": True,
        "affects_present_count": False,
        "fraction": Decimal("1.0"),
        "color_code": "#e83e8c",
        "display_order": 5,
    },
    {
        "code": "GH",
        "label": "General Holiday",
        "description": "General holiday (Historical)",
        "is_payable": True,
        "affects_present_count": False,
        "fraction": Decimal("1.0"),
        "color_code": "#e83e8c",
        "display_order": 5,
    },
    {
        "code": "WO",
        "label": "Weekly Off",
        "description": "Weekly off day",
        "is_payable": True,
        "affects_present_count": False,
        "fraction": Decimal("1.0"),
        "color_code": "#6c757d",
        "display_order": 6,
    },
    {
        "code": "CO",
        "label": "Compensatory Off",
        "description": "Compensatory off day",
        "is_payable": True,
        "affects_present_count": False,
        "fraction": Decimal("1.0"),
        "color_code": "#20c997",
        "display_order": 7,
    },
    {
        "code": "NH",
        "label": "National Holiday",
        "description": "National holiday",
        "is_payable": True,
        "affects_present_count": False,
        "fraction": Decimal("1.0"),
        "color_code": "#007bff",
        "display_order": 5,
    },
]
