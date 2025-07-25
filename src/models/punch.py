"""Punch in/out models with geo-tagging and geo-fencing support"""

from datetime import datetime, date, timezone
from typing import Optional, Dict, Any, List, TYPE_CHECKING
from sqlalchemy import String, DateTime, Date, Numeric, ForeignKey, Index, JSON, Text
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, INET
from decimal import Decimal
import uuid

from src.db.database import Base

if TYPE_CHECKING:
    from src.models.employee import Employee
    from src.models.shift import EmployeeShiftMapping
    from src.models.location import Location


class PunchRecord(Base):
    """
    Punch in/out record model with geo-tagging and geo-fencing support.
    
    This model manages:
    - Individual punch in/out events
    - Geo-location validation with expected work location
    - Shift mapping based on HR/Manager roster submissions
    - Remote access tracking with IP logging
    - Comprehensive audit logging for compliance
    """
    __tablename__ = "punch_records"

    # Primary identification
    punch_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Employee association
    employee_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    
    # Shift mapping as per roster submitted by HR/Manager
    shift_mapping_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employee_shift_mappings.id"), index=True)
    
    # Geo-location data (actual punch location)
    lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 8), nullable=True)  # Latitude with high precision
    long: Mapped[Optional[Decimal]] = mapped_column(Numeric(11, 8), nullable=True)  # Longitude with high precision
    
    # Network information
    remote_ip: Mapped[Optional[str]] = mapped_column(INET, nullable=True, index=True)  # PostgreSQL INET type for IP addresses
    
    # Punch timing information
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)  # Punch date
    punch_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)  # Punch in timestamp with timezone
    punch_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)  # Punch out timestamp with timezone
    
    # Calculated work hours
    total_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)  # Total hours worked (e.g., 8.50)
    
    # Expected location based on work location (for geo-fencing validation)
    expected_lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 8), nullable=True)  # Expected latitude from work location
    expected_long: Mapped[Optional[Decimal]] = mapped_column(Numeric(11, 8), nullable=True)  # Expected longitude from work location
    
    # Geo-fencing validation results
    location_validation_status: Mapped[Optional[str]] = mapped_column(String(20), index=True)  # VALID, INVALID, EXCEPTION, REMOTE
    distance_from_office: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)  # Distance in meters
    geo_fence_radius: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 2), nullable=True)  # Allowed radius in meters
    
    # Work location reference
    work_location_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("locations.id"), index=True)
    
    # Device and access information
    device_type: Mapped[Optional[str]] = mapped_column(String(20), index=True)  # MOBILE, WEB, KIOSK, API
    device_info: Mapped[Optional[str]] = mapped_column(Text)  # Device details (user agent, model, etc.)
    
    # Punch validation and status
    punch_status: Mapped[str] = mapped_column(String(20), nullable=False, default="VALID", index=True)  # VALID, INVALID, PENDING, EXCEPTION
    validation_notes: Mapped[Optional[str]] = mapped_column(Text)  # Validation or exception notes
    
    # Overtime and break tracking
    regular_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)  # Regular shift hours
    overtime_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)  # Overtime hours
    break_time_taken: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2), nullable=True)  # Break time in hours
    
    # Attendance flags
    is_late: Mapped[bool] = mapped_column(default=False, index=True)  # Late arrival flag
    is_early_out: Mapped[bool] = mapped_column(default=False, index=True)  # Early departure flag
    is_holiday: Mapped[bool] = mapped_column(default=False, index=True)  # Holiday work flag
    is_weekend: Mapped[bool] = mapped_column(default=False, index=True)  # Weekend work flag
    
    # Comprehensive audit logging
    audit_log: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)  # Detailed audit trail
    
    # Standard audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    created_by_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=True)  # Defaults to system/admin
    
    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id], back_populates="punch_records")
    shift_mapping: Mapped[Optional["EmployeeShiftMapping"]] = relationship("EmployeeShiftMapping")
    work_location: Mapped[Optional["Location"]] = relationship("Location")
    created_by: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[created_by_id])
    
    # Database indexes for performance optimization
    __table_args__ = (
        # Primary search indexes
        Index('ix_punch_records_employee_date', 'employee_id', 'date'),
        Index('ix_punch_records_date_status', 'date', 'punch_status'),
        Index('ix_punch_records_employee_datetime', 'employee_id', 'punch_in', 'punch_out'),
        
        # Geo-location indexes
        Index('ix_punch_records_location', 'lat', 'long'),
        Index('ix_punch_records_geo_validation', 'location_validation_status', 'work_location_id'),
        
        # Attendance analysis indexes
        Index('ix_punch_records_late_early', 'is_late', 'is_early_out', 'date'),
        Index('ix_punch_records_overtime', 'overtime_hours', 'date'),
        Index('ix_punch_records_holiday_weekend', 'is_holiday', 'is_weekend', 'date'),
        
        # Audit and security indexes
        Index('ix_punch_records_ip_device', 'remote_ip', 'device_type'),
        Index('ix_punch_records_created', 'created_at', 'created_by_id'),
    )
    
    def __repr__(self) -> str:
        return f"<PunchRecord(employee_id='{self.employee_id}', date='{self.date}', status='{self.punch_status}')>"
    
    @property
    def is_complete_punch(self) -> bool:
        """Check if both punch in and punch out are recorded"""
        return self.punch_in is not None and self.punch_out is not None
    
    @property
    def work_duration(self) -> Optional[Decimal]:
        """Calculate work duration in hours"""
        if not self.is_complete_punch:
            return None
        
        duration_seconds = (self.punch_out - self.punch_in).total_seconds()
        duration_hours = Decimal(str(duration_seconds / 3600)).quantize(Decimal('0.01'))
        return duration_hours
    
    @property
    def is_within_geo_fence(self) -> bool:
        """Check if punch location is within allowed geo-fence"""
        return self.location_validation_status == "VALID"
    
    @property
    def punch_summary(self) -> str:
        """Human-readable punch summary"""
        if self.is_complete_punch:
            return f"IN: {self.punch_in.strftime('%H:%M')} - OUT: {self.punch_out.strftime('%H:%M')} ({self.total_hours}h)"
        elif self.punch_in:
            return f"IN: {self.punch_in.strftime('%H:%M')} - Still working"
        else:
            return "No punch recorded"
    
    def calculate_total_hours(self) -> Optional[Decimal]:
        """Calculate and update total hours worked"""
        if not self.is_complete_punch:
            return None
        
        # Calculate base work duration
        work_duration = self.work_duration
        if work_duration is None:
            return None
        
        # Subtract break time if recorded
        if self.break_time_taken:
            work_duration -= self.break_time_taken
        
        # Ensure minimum 0 hours
        self.total_hours = max(Decimal('0.00'), work_duration)
        return self.total_hours
    
    def update_audit_log(self, action: str, details: Dict[str, Any], user_id: Optional[UUID] = None) -> None:
        """Add entry to audit log"""
        if self.audit_log is None:
            self.audit_log = []
        
        audit_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "details": details,
            "user_id": str(user_id) if user_id else None
        }
        
        self.audit_log.append(audit_entry)
    
    def validate_geo_location(self, allowed_radius_meters: float = 100.0) -> None:
        """Validate punch location against expected work location"""
        if not (self.lat and self.long and self.expected_lat and self.expected_long):
            self.location_validation_status = "NO_LOCATION"
            return
        
        # Calculate distance using Haversine formula (simplified)
        import math
        
        lat1, lon1 = float(self.lat), float(self.long)
        lat2, lon2 = float(self.expected_lat), float(self.expected_long)
        
        # Convert to radians
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        
        # Haversine formula
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        r = 6371000  # Radius of Earth in meters
        
        distance = r * c
        self.distance_from_office = Decimal(str(round(distance, 2)))
        self.geo_fence_radius = Decimal(str(allowed_radius_meters))
        
        # Set validation status
        if distance <= allowed_radius_meters:
            self.location_validation_status = "VALID"
        else:
            self.location_validation_status = "INVALID"
            self.validation_notes = f"Punch location is {distance:.0f}m away from office (allowed: {allowed_radius_meters}m)"


class AttendanceRecord(Base):
    """
    Daily attendance summary model derived from punch records.
    
    This model provides:
    - Daily attendance summaries
    - Calculated work hours and overtime
    - Attendance status tracking
    - Performance metrics
    """
    __tablename__ = "attendance_records"

    # Primary identification
    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Employee and date association
    employee_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    
    # Shift information
    shift_mapping_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employee_shift_mappings.id"), index=True)
    
    # Attendance summary
    first_punch_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_punch_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # Work hours summary
    total_hours_worked: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    regular_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    overtime_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    break_time_taken: Mapped[Optional[Decimal]] = mapped_column(Numeric(4, 2), nullable=True)
    
    # Attendance status
    attendance_status: Mapped[str] = mapped_column(String(20), nullable=False, default="PRESENT", index=True)  # PRESENT, ABSENT, LATE, EARLY_OUT, HALF_DAY
    
    # Flags
    is_holiday: Mapped[bool] = mapped_column(default=False, index=True)
    is_weekend: Mapped[bool] = mapped_column(default=False, index=True)
    is_leave: Mapped[bool] = mapped_column(default=False, index=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    employee: Mapped["Employee"] = relationship("Employee", foreign_keys=[employee_id], overlaps="attendance_records")
    shift_mapping: Mapped[Optional["EmployeeShiftMapping"]] = relationship("EmployeeShiftMapping")
    punch_records: Mapped[List["PunchRecord"]] = relationship("PunchRecord", 
                                                              primaryjoin="and_(AttendanceRecord.employee_id==PunchRecord.employee_id, "
                                                                         "AttendanceRecord.attendance_date==PunchRecord.date)",
                                                              foreign_keys="PunchRecord.employee_id",
                                                              viewonly=True)
    
    # Unique constraint: one attendance record per employee per date
    __table_args__ = (
        Index('ix_attendance_employee_date', 'employee_id', 'attendance_date', unique=True),
        Index('ix_attendance_status_date', 'attendance_status', 'attendance_date'),
        Index('ix_attendance_hours', 'total_hours_worked', 'overtime_hours'),
    )
    
    def __repr__(self) -> str:
        return f"<AttendanceRecord(employee_id='{self.employee_id}', date='{self.attendance_date}', status='{self.attendance_status}')>"