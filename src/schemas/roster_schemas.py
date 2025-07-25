from datetime import datetime, date
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, validator
from enum import Enum

from src.models.roster import RosterStatus


class ValidationError(BaseModel):
    """Individual validation error for a specific row/field"""
    row_number: int = Field(..., description="Row number (1-based)")
    field: Optional[str] = Field(None, description="Field name that failed validation")
    error: str = Field(..., description="Error description")
    current_value: Optional[str] = Field(None, description="Current invalid value")
    suggested_value: Optional[str] = Field(None, description="Suggested correction")


class ValidationSummary(BaseModel):
    """Summary of validation results"""
    total_rows: int = Field(..., description="Total number of rows processed")
    valid_rows: int = Field(..., description="Number of valid rows")
    invalid_rows: int = Field(..., description="Number of invalid rows")
    total_errors: int = Field(..., description="Total number of validation errors")
    is_valid: bool = Field(..., description="True if all rows are valid")


class RosterValidationRequest(BaseModel):
    """Request model for roster validation"""
    roster_data: List[Dict[str, Any]] = Field(
        ..., 
        description="List of roster rows to validate",
        min_items=1
    )
    
    class Config:
        schema_extra = {
            "example": {
                "roster_data": [
                    {
                        "SL_NO": 1,
                        "CLIENT": "Apple",
                        "EMP_ID": "EMPID1001", 
                        "Location": "CHE",
                        "Department": "Network Security",
                        "Role": "L1",
                        "NAME": "John Doe",
                        "day_1": "General",
                        "day_2": "Morning",
                        "day_3": "WO"
                    }
                ]
            }
        }


class RosterValidationResponse(BaseModel):
    """Response model for roster validation"""
    is_valid: bool = Field(..., description="Overall validation status")
    summary: ValidationSummary = Field(..., description="Validation summary")
    errors: List[ValidationError] = Field(default=[], description="List of validation errors")
    recommendations: List[str] = Field(default=[], description="List of recommendations to fix issues")
    validated_at: datetime = Field(..., description="Timestamp when validation was performed")
    
    class Config:
        schema_extra = {
            "example": {
                "is_valid": False,
                "summary": {
                    "total_rows": 5,
                    "valid_rows": 3,
                    "invalid_rows": 2,
                    "total_errors": 4,
                    "is_valid": False
                },
                "errors": [
                    {
                        "row_number": 2,
                        "field": "EMP_ID",
                        "error": "Employee ID 'EMPID9999' not found in system",
                        "current_value": "EMPID9999",
                        "suggested_value": None
                    }
                ],
                "recommendations": [
                    "Employee 'EMPID9999' needs to be created in the system before roster assignment",
                    "Valid shift codes are: General, Morning, Afternoon, Night, WO, Holiday, Comp OFF"
                ],
                "validated_at": "2025-01-24T10:30:00"
            }
        }


class RosterMappingRequest(BaseModel):
    """Request model for mapping validated roster data to shifts"""
    roster_data: List[Dict[str, Any]] = Field(
        ..., 
        description="Pre-validated roster data to map",
        min_items=1
    )
    effective_date: datetime = Field(
        default_factory=datetime.utcnow,
        description="Date from which the shift mapping becomes effective"
    )
    notes: Optional[str] = Field(
        None,
        description="Optional notes about this roster mapping"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "roster_data": [
                    {
                        "SL_NO": 1,
                        "CLIENT": "Apple",
                        "EMP_ID": "EMPID1001", 
                        "Location": "CHE",
                        "Department": "Network Security",
                        "Role": "L1",
                        "NAME": "John Doe",
                        "day_1": "General",
                        "day_2": "Morning"
                    }
                ],
                "effective_date": "2025-01-25T00:00:00",
                "notes": "January 2025 roster mapping"
            }
        }


class ValidationSchemaResponse(BaseModel):
    """Response model for validation schema"""
    valid_shift_codes: List[str] = Field(..., description="List of valid shift codes")
    valid_location_codes: List[str] = Field(..., description="List of valid location codes")
    sample_employee_ids: List[str] = Field(..., description="Sample employee IDs for reference")
    required_fields: List[str] = Field(..., description="List of required fields")
    updated_at: datetime = Field(..., description="Schema last updated timestamp")
    
    class Config:
        schema_extra = {
            "example": {
                "valid_shift_codes": ["General", "Morning", "Afternoon", "Night", "WO", "Holiday", "Comp OFF"],
                "valid_location_codes": ["CHE", "HYD", "MUM", "CHN"],
                "sample_employee_ids": ["EMPID1001", "EMPID1002", "EMPID1003"],
                "required_fields": ["SL_NO", "CLIENT", "EMP_ID", "Location", "Department", "Role", "NAME"],
                "updated_at": "2025-01-24T10:30:00"
            }
        }


# Enhanced request schemas for roster submissions
class RosterValidationRequestEnhanced(BaseModel):
    """Enhanced request schema for roster validation"""
    roster_data: List[Dict[str, Any]] = Field(..., description="Roster data rows")
    week_off_config: Optional[List[str]] = Field(default=[], description="Week-off days configuration")
    title: Optional[str] = Field(None, description="Roster title")
    description: Optional[str] = Field(None, description="Roster description")


class RosterMappingRequestEnhanced(BaseModel):
    """Enhanced request schema for roster mapping/submission"""
    roster_data: List[Dict[str, Any]] = Field(..., description="Validated roster data")
    title: str = Field(..., min_length=1, max_length=200, description="Roster submission title")
    description: Optional[str] = Field(None, description="Roster submission description")
    roster_start_date: date = Field(..., description="Roster period start date")
    roster_end_date: date = Field(..., description="Roster period end date")
    week_off_config: List[str] = Field(default=[], description="Week-off days configuration")
    effective_from: Optional[date] = Field(None, description="When this roster becomes effective")
    notes: Optional[str] = Field(None, description="Additional notes")

    @validator('roster_end_date')
    def validate_date_range(cls, v, values):
        if 'roster_start_date' in values and v < values['roster_start_date']:
            raise ValueError('End date must be after or equal to start date')
        return v


# Roster submission schemas
class RosterSubmissionBase(BaseModel):
    """Base schema for roster submission"""
    title: str = Field(..., min_length=1, max_length=200, description="Roster title")
    description: Optional[str] = Field(None, description="Roster description")
    roster_start_date: date = Field(..., description="Roster period start date")
    roster_end_date: date = Field(..., description="Roster period end date")


class RosterSubmissionCreate(RosterSubmissionBase):
    """Schema for creating roster submission"""
    original_filename: Optional[str] = Field(None, max_length=255)
    file_size: Optional[int] = Field(None, ge=0)
    total_rows: int = Field(default=0, ge=0)
    total_employees: int = Field(default=0, ge=0)
    week_off_config: List[str] = Field(default=[])


class RosterSubmissionUpdate(BaseModel):
    """Schema for updating roster submission"""
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = Field(None)
    status: Optional[RosterStatus] = Field(None)


class RosterSubmissionResponse(RosterSubmissionBase):
    """Schema for roster submission response"""
    id: str = Field(..., description="Submission UUID")
    status: RosterStatus = Field(..., description="Submission status")
    
    # File information
    original_filename: Optional[str] = Field(None)
    file_size: Optional[int] = Field(None)
    total_rows: int = Field(..., description="Total rows in submission")
    total_employees: int = Field(..., description="Total employees in submission")
    
    # Processing statistics
    successful_entries: int = Field(..., description="Successfully processed entries")
    failed_entries: int = Field(..., description="Failed entries")
    processing_success_rate: float = Field(..., description="Success rate percentage")
    duration_days: int = Field(..., description="Roster duration in days")
    
    # Week-off configuration
    week_off_config: Optional[List[str]] = Field(None)
    
    # Timestamps
    submitted_at: datetime = Field(..., description="Submission timestamp")
    processed_at: Optional[datetime] = Field(None, description="Processing completion timestamp")
    created_at: datetime
    updated_at: datetime
    
    # Submitter information
    submitted_by_id: str = Field(..., description="Submitter employee ID")
    submitted_by_name: Optional[str] = Field(None, description="Submitter name")
    processed_by_id: Optional[str] = Field(None, description="Processor employee ID")
    processed_by_name: Optional[str] = Field(None, description="Processor name")
    
    # Validation and processing results
    validation_errors: Optional[Dict[str, Any]] = Field(None)
    processing_logs: Optional[Dict[str, Any]] = Field(None)
    
    class Config:
        from_attributes = True


class RosterEntryBase(BaseModel):
    """Base schema for roster entry"""
    employee_id: str = Field(..., description="Employee UUID")
    roster_date: date = Field(..., description="Roster date")
    shift_code: Optional[str] = Field(None, description="Shift code")
    is_week_off: bool = Field(default=False)
    is_holiday: bool = Field(default=False)


class RosterEntryCreate(RosterEntryBase):
    """Schema for creating roster entry"""
    roster_submission_id: str = Field(..., description="Roster submission UUID")
    shift_id: Optional[str] = Field(None, description="Shift UUID")
    location_id: Optional[str] = Field(None, description="Location UUID")
    original_data: Optional[Dict[str, Any]] = Field(None)
    effective_from: date = Field(..., description="Effective from date")
    effective_to: Optional[date] = Field(None, description="Effective to date")


class RosterEntryResponse(RosterEntryBase):
    """Schema for roster entry response"""
    id: str = Field(..., description="Entry UUID")
    roster_submission_id: str = Field(..., description="Roster submission UUID")
    
    # Assignment details
    shift_id: Optional[str] = Field(None)
    location_id: Optional[str] = Field(None)
    
    # Processing status
    is_processed: bool = Field(..., description="Whether entry is processed")
    processing_error: Optional[str] = Field(None, description="Processing error if any")
    
    # Effective period
    effective_from: date
    effective_to: Optional[date] = None
    is_current: bool = Field(..., description="Whether entry is currently effective")
    
    # Assignment metadata
    is_manual_override: bool = Field(default=False)
    
    # Related information
    employee_name: Optional[str] = Field(None, description="Employee name")
    shift_name: Optional[str] = Field(None, description="Shift name")
    location_name: Optional[str] = Field(None, description="Location name")
    
    # Timestamps
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# List and filter schemas
class RosterSubmissionListQuery(BaseModel):
    """Query parameters for roster submission list"""
    status: Optional[RosterStatus] = Field(None, description="Filter by status")
    submitted_by_id: Optional[str] = Field(None, description="Filter by submitter")
    start_date: Optional[date] = Field(None, description="Filter by roster start date (from)")
    end_date: Optional[date] = Field(None, description="Filter by roster end date (to)")
    year: Optional[int] = Field(None, ge=2020, le=2050, description="Filter by year")
    month: Optional[int] = Field(None, ge=1, le=12, description="Filter by month")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


class RosterEntryListQuery(BaseModel):
    """Query parameters for roster entry list"""
    roster_submission_id: Optional[str] = Field(None, description="Filter by submission")
    employee_id: Optional[str] = Field(None, description="Filter by employee")
    roster_date: Optional[date] = Field(None, description="Filter by specific date")
    start_date: Optional[date] = Field(None, description="Filter by date range (from)")
    end_date: Optional[date] = Field(None, description="Filter by date range (to)")
    shift_id: Optional[str] = Field(None, description="Filter by shift")
    location_id: Optional[str] = Field(None, description="Filter by location")
    is_current: Optional[bool] = Field(None, description="Filter by current effectiveness")
    is_week_off: Optional[bool] = Field(None, description="Filter by week-off status")
    is_holiday: Optional[bool] = Field(None, description="Filter by holiday status")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


# Response wrappers
class RosterSubmissionListResponse(BaseModel):
    """Response for roster submission list"""
    submissions: List[RosterSubmissionResponse]
    total: int
    skip: int
    limit: int


class RosterEntryListResponse(BaseModel):
    """Response for roster entry list"""
    entries: List[RosterEntryResponse]
    total: int
    skip: int
    limit: int


# Statistics and dashboard schemas
class RosterStatistics(BaseModel):
    """Roster statistics for dashboard"""
    total_submissions: int = Field(..., description="Total roster submissions")
    pending_submissions: int = Field(..., description="Pending submissions")
    completed_submissions: int = Field(..., description="Completed submissions")
    failed_submissions: int = Field(..., description="Failed submissions")
    
    # Recent activity
    recent_submissions: List[RosterSubmissionResponse] = Field(..., description="Recent submissions")
    
    # Processing statistics
    avg_processing_time: Optional[float] = Field(None, description="Average processing time in minutes")
    success_rate: float = Field(..., description="Overall success rate percentage")
    
    # Employee coverage
    total_employees_covered: int = Field(..., description="Total employees with roster entries")
    active_roster_entries: int = Field(..., description="Currently active roster entries")


class EmployeeRosterSummary(BaseModel):
    """Employee roster summary"""
    employee_id: str = Field(..., description="Employee UUID")
    employee_name: str = Field(..., description="Employee name")
    current_shift: Optional[str] = Field(None, description="Current assigned shift")
    upcoming_shifts: List[Dict[str, Any]] = Field(..., description="Upcoming shift assignments")
    recent_changes: List[Dict[str, Any]] = Field(..., description="Recent roster changes")


# Processing log schemas
class RosterProcessingLogResponse(BaseModel):
    """Schema for processing log response"""
    id: str = Field(..., description="Log UUID")
    roster_submission_id: str = Field(..., description="Roster submission UUID")
    step: str = Field(..., description="Processing step")
    message: str = Field(..., description="Log message")
    level: str = Field(..., description="Log level")
    context_data: Optional[Dict[str, Any]] = Field(None, description="Additional context")
    logged_at: datetime = Field(..., description="Log timestamp")
    
    class Config:
        from_attributes = True