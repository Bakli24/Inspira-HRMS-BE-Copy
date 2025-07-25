"""Pydantic schemas for punch in/out operations"""

from datetime import datetime, date
from typing import Optional, Dict, Any, List
from decimal import Decimal
from pydantic import BaseModel, Field, validator
from uuid import UUID


class PunchLocationRequest(BaseModel):
    """Schema for punch location data from client"""
    lat: float = Field(..., ge=-90, le=90, description="Latitude coordinate")
    long: float = Field(..., ge=-180, le=180, description="Longitude coordinate")
    accuracy: Optional[float] = Field(None, ge=0, description="GPS accuracy in meters")


class DeviceInfoRequest(BaseModel):
    """Schema for device information"""
    device_type: str = Field(..., description="Device type: MOBILE, WEB, KIOSK")
    device_info: Optional[str] = Field(None, description="Device details (user agent, model, etc.)")
    app_version: Optional[str] = Field(None, description="App version if applicable")


class PunchInRequest(BaseModel):
    """Schema for punch in request"""
    location: PunchLocationRequest
    device: DeviceInfoRequest
    notes: Optional[str] = Field(None, max_length=500, description="Optional punch notes")
    
    class Config:
        schema_extra = {
            "example": {
                "location": {
                    "lat": 12.9716,
                    "long": 77.5946,
                    "accuracy": 5.0
                },
                "device": {
                    "device_type": "MOBILE",
                    "device_info": "iPhone 14 Pro",
                    "app_version": "1.0.0"
                },
                "notes": "Arrived on time"
            }
        }


class PunchOutRequest(BaseModel):
    """Schema for punch out request"""
    location: PunchLocationRequest
    device: DeviceInfoRequest
    break_time_taken: Optional[float] = Field(None, ge=0, le=24, description="Break time in hours")
    notes: Optional[str] = Field(None, max_length=500, description="Optional punch notes")
    
    class Config:
        schema_extra = {
            "example": {
                "location": {
                    "lat": 12.9716,
                    "long": 77.5946,
                    "accuracy": 5.0
                },
                "device": {
                    "device_type": "MOBILE",
                    "device_info": "iPhone 14 Pro",
                    "app_version": "1.0.0"
                },
                "break_time_taken": 1.0,
                "notes": "Completed all tasks"
            }
        }


class PunchRecordResponse(BaseModel):
    """Schema for punch record response"""
    punch_id: UUID
    employee_id: UUID
    date: date
    punch_in: Optional[datetime]
    punch_out: Optional[datetime]
    total_hours: Optional[Decimal]
    
    # Location data
    lat: Optional[Decimal]
    long: Optional[Decimal]
    expected_lat: Optional[Decimal]
    expected_long: Optional[Decimal]
    
    # Validation results
    location_validation_status: Optional[str]
    distance_from_office: Optional[Decimal]
    geo_fence_radius: Optional[Decimal]
    
    # Work hours breakdown
    regular_hours: Optional[Decimal]
    overtime_hours: Optional[Decimal]
    break_time_taken: Optional[Decimal]
    
    # Status flags
    punch_status: str
    is_late: bool
    is_early_out: bool
    is_holiday: bool
    is_weekend: bool
    
    # Device info
    device_type: Optional[str]
    remote_ip: Optional[str]
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class PunchStatusResponse(BaseModel):
    """Schema for current punch status"""
    is_punched_in: bool
    current_punch_record: Optional[PunchRecordResponse]
    today_total_hours: Optional[Decimal]
    shift_start_time: Optional[str]
    shift_end_time: Optional[str]
    expected_location: Optional[Dict[str, float]]
    geo_fence_radius: float = 100.0
    
    class Config:
        schema_extra = {
            "example": {
                "is_punched_in": True,
                "current_punch_record": {
                    "punch_id": "550e8400-e29b-41d4-a716-446655440000",
                    "punch_in": "2025-01-15T09:00:00Z",
                    "location_validation_status": "VALID"
                },
                "today_total_hours": "7.5",
                "shift_start_time": "09:00",
                "shift_end_time": "18:00",
                "expected_location": {
                    "lat": 12.9716,
                    "long": 77.5946
                },
                "geo_fence_radius": 100.0
            }
        }


class AttendanceRecordResponse(BaseModel):
    """Schema for attendance record response"""
    id: UUID
    employee_id: UUID
    attendance_date: date
    
    # Attendance summary
    first_punch_in: Optional[datetime]
    last_punch_out: Optional[datetime]
    
    # Work hours
    total_hours_worked: Optional[Decimal]
    regular_hours: Optional[Decimal]
    overtime_hours: Optional[Decimal]
    break_time_taken: Optional[Decimal]
    
    # Status
    attendance_status: str
    is_holiday: bool
    is_weekend: bool
    is_leave: bool
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class AttendanceHistoryQuery(BaseModel):
    """Schema for attendance history query parameters"""
    start_date: Optional[date] = Field(None, description="Start date for history")
    end_date: Optional[date] = Field(None, description="End date for history")
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(30, ge=1, le=100, description="Items per page")
    
    @validator('end_date')
    def end_date_after_start_date(cls, v, values):
        if v and values.get('start_date') and v < values['start_date']:
            raise ValueError('end_date must be after start_date')
        return v


class AttendanceHistoryResponse(BaseModel):
    """Schema for attendance history response"""
    records: List[AttendanceRecordResponse]
    total_count: int
    page: int
    page_size: int
    total_pages: int
    
    # Summary stats
    total_work_days: int
    total_hours_worked: Decimal
    average_hours_per_day: Decimal
    late_days: int
    early_out_days: int


class PunchValidationResponse(BaseModel):
    """Schema for punch validation response"""
    is_valid: bool
    validation_message: str
    distance_from_office: Optional[float]
    allowed_radius: float
    shift_timing_valid: bool
    shift_message: Optional[str]
    
    class Config:
        schema_extra = {
            "example": {
                "is_valid": True,
                "validation_message": "Punch location is valid",
                "distance_from_office": 45.2,
                "allowed_radius": 100.0,
                "shift_timing_valid": True,
                "shift_message": "Within shift timing"
            }
        }


class ErrorResponse(BaseModel):
    """Schema for error responses"""
    error: str
    message: str
    details: Optional[Dict[str, Any]] = None
    
    class Config:
        schema_extra = {
            "example": {
                "error": "VALIDATION_ERROR",
                "message": "Punch location is outside allowed geo-fence",
                "details": {
                    "distance_from_office": 250.5,
                    "allowed_radius": 100.0
                }
            }
        }