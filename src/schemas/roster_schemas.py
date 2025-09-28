from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, validator

from src.models.roster import RosterStatus


class ValidationError(BaseModel):
    """Individual validation error for a specific row/field"""

    row_number: int | None = Field(
        None, description="Row number (1-based), None for system-level validations"
    )
    field: str | None = Field(None, description="Field name that failed validation")
    error: str = Field(..., description="Error description")
    current_value: str | None = Field(None, description="Current invalid value")
    suggested_value: str | None = Field(None, description="Suggested correction")


class ValidationSummary(BaseModel):
    """Summary of validation results"""

    total_rows: int = Field(..., description="Total number of rows processed")
    valid_rows: int = Field(..., description="Number of valid rows")
    invalid_rows: int = Field(..., description="Number of invalid rows")
    total_errors: int = Field(..., description="Total number of validation errors")
    is_valid: bool = Field(..., description="True if all rows are valid")


class RosterValidationRequest(BaseModel):
    """Request model for roster validation"""

    roster_data: list[dict[str, Any]] = Field(
        ..., description="List of roster rows to validate", min_items=1
    )
    roster_start_date: date | None = Field(
        None, description="Start date of the roster period (for night shift validation)"
    )
    roster_end_date: date | None = Field(
        None, description="End date of the roster period (for night shift validation)"
    )

    class Config:
        json_schema_extra = {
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
                        "day_3": "WO",
                    }
                ]
            }
        }


class RosterValidationResponse(BaseModel):
    """Response model for roster validation"""

    is_valid: bool = Field(..., description="Overall validation status")
    summary: ValidationSummary = Field(..., description="Validation summary")
    errors: list[ValidationError] = Field(default=[], description="List of validation errors")
    recommendations: list[str] = Field(
        default=[], description="List of recommendations to fix issues"
    )
    validated_at: datetime = Field(..., description="Timestamp when validation was performed")

    class Config:
        json_schema_extra = {
            "example": {
                "is_valid": False,
                "summary": {
                    "total_rows": 5,
                    "valid_rows": 3,
                    "invalid_rows": 2,
                    "total_errors": 4,
                    "is_valid": False,
                },
                "errors": [
                    {
                        "row_number": 2,
                        "field": "EMP_ID",
                        "error": "Employee ID 'EMPID9999' not found in system",
                        "current_value": "EMPID9999",
                        "suggested_value": None,
                    }
                ],
                "recommendations": [
                    "Employee 'EMPID9999' needs to be created in the system before roster assignment",
                    "Valid shift codes are: General, Morning, Afternoon, Night, WO, Holiday, Comp OFF",
                ],
                "validated_at": "2025-01-24T10:30:00",
            }
        }


class RosterMappingRequest(BaseModel):
    """Request model for mapping validated roster data to shifts"""

    roster_data: list[dict[str, Any]] = Field(
        ..., description="Pre-validated roster data to map", min_items=1
    )
    effective_date: datetime = Field(
        default_factory=datetime.utcnow,
        description="Date from which the shift mapping becomes effective",
    )
    notes: str | None = Field(None, description="Optional notes about this roster mapping")

    class Config:
        json_schema_extra = {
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
                    }
                ],
                "effective_date": "2025-01-25T00:00:00",
                "notes": "January 2025 roster mapping",
            }
        }


class ValidationSchemaResponse(BaseModel):
    """Response model for validation schema"""

    valid_shift_codes: list[str] = Field(..., description="List of valid shift codes")
    valid_location_codes: list[str] = Field(..., description="List of valid location codes")
    sample_employee_ids: list[str] = Field(..., description="Sample employee IDs for reference")
    required_fields: list[str] = Field(..., description="List of required fields")
    updated_at: datetime = Field(..., description="Schema last updated timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "valid_shift_codes": [
                    "General",
                    "Morning",
                    "Afternoon",
                    "Night",
                    "WO",
                    "Holiday",
                    "Comp OFF",
                ],
                "valid_location_codes": ["CHE", "HYD", "MUM", "CHN"],
                "sample_employee_ids": ["EMPID1001", "EMPID1002", "EMPID1003"],
                "required_fields": [
                    "SL_NO",
                    "CLIENT",
                    "EMP_ID",
                    "Location",
                    "Department",
                    "Role",
                    "NAME",
                ],
                "updated_at": "2025-01-24T10:30:00",
            }
        }


# Enhanced request schemas for roster submissions
class RosterValidationRequestEnhanced(BaseModel):
    """Enhanced request schema for roster validation"""

    roster_data: list[dict[str, Any]] = Field(..., description="Roster data rows")
    week_off_config: list[str] | None = Field(default=[], description="Week-off days configuration")
    title: str | None = Field(None, description="Roster title")
    description: str | None = Field(None, description="Roster description")


class RosterMappingRequestEnhanced(BaseModel):
    """Enhanced request schema for roster mapping/submission"""

    roster_data: list[dict[str, Any]] = Field(..., description="Validated roster data")
    title: str = Field(..., min_length=1, max_length=200, description="Roster submission title")
    description: str | None = Field(None, description="Roster submission description")
    roster_start_date: date = Field(..., description="Roster period start date")
    roster_end_date: date = Field(..., description="Roster period end date")
    week_off_config: list[str] = Field(default=[], description="Week-off days configuration")
    effective_from: date | None = Field(None, description="When this roster becomes effective")
    # File information (optional)
    original_filename: str | None = Field(None, max_length=255, description="Original filename")
    file_path: str | None = Field(None, max_length=500, description="File path in media directory")
    file_size: int | None = Field(None, ge=0, description="File size in bytes")
    notes: str | None = Field(None, description="Additional notes")

    @validator("roster_end_date")
    def validate_date_range(cls, v, values):
        if "roster_start_date" in values and v < values["roster_start_date"]:
            raise ValueError("End date must be after or equal to start date")
        return v


# Roster submission schemas
class RosterSubmissionBase(BaseModel):
    """Base schema for roster submission"""

    title: str = Field(..., min_length=1, max_length=200, description="Roster title")
    description: str | None = Field(None, description="Roster description")
    roster_start_date: date = Field(..., description="Roster period start date")
    roster_end_date: date = Field(..., description="Roster period end date")


class RosterSubmissionCreate(RosterSubmissionBase):
    """Schema for creating roster submission"""

    original_filename: str | None = Field(None, max_length=255)
    file_path: str | None = Field(None, max_length=500)
    file_size: int | None = Field(None, ge=0)
    total_rows: int = Field(default=0, ge=0)
    total_employees: int = Field(default=0, ge=0)
    week_off_config: list[str] = Field(default=[])


class RosterSubmissionUpdate(BaseModel):
    """Schema for updating roster submission"""

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None)
    status: RosterStatus | None = Field(None)


class RosterSubmissionResponse(RosterSubmissionBase):
    """Schema for roster submission response"""

    id: str = Field(..., description="Submission UUID")
    status: RosterStatus = Field(..., description="Submission status")

    # File information
    original_filename: str | None = Field(None)
    file_path: str | None = Field(None)
    file_size: int | None = Field(None)
    total_rows: int = Field(..., description="Total rows in submission")
    total_employees: int = Field(..., description="Total employees in submission")

    # Processing statistics
    successful_entries: int = Field(..., description="Successfully processed entries")
    failed_entries: int = Field(..., description="Failed entries")
    processing_success_rate: float = Field(..., description="Success rate percentage")
    duration_days: int = Field(..., description="Roster duration in days")

    # Week-off configuration
    week_off_config: list[str] | None = Field(None)

    # Timestamps
    submitted_at: datetime = Field(..., description="Submission timestamp")
    processed_at: datetime | None = Field(None, description="Processing completion timestamp")
    created_at: datetime
    updated_at: datetime

    # Submitter information
    submitted_by_id: str = Field(..., description="Submitter employee ID")
    submitted_by_name: str | None = Field(None, description="Submitter name")
    processed_by_id: str | None = Field(None, description="Processor employee ID")
    processed_by_name: str | None = Field(None, description="Processor name")

    # Validation and processing results
    validation_errors: dict[str, Any] | None = Field(None)
    processing_logs: dict[str, Any] | None = Field(None)

    class Config:
        from_attributes = True


class RosterEntryBase(BaseModel):
    """Base schema for roster entry"""

    employee_id: str = Field(..., description="Employee UUID")
    roster_date: date = Field(..., description="Roster date")
    shift_code: str | None = Field(None, description="Shift code")
    is_week_off: bool = Field(default=False)
    is_holiday: bool = Field(default=False)


class RosterEntryCreate(RosterEntryBase):
    """Schema for creating roster entry"""

    roster_submission_id: str = Field(..., description="Roster submission UUID")
    shift_id: str | None = Field(None, description="Shift UUID")
    location_id: str | None = Field(None, description="Location UUID")
    original_data: dict[str, Any] | None = Field(None)
    effective_from: date = Field(..., description="Effective from date")
    effective_to: date | None = Field(None, description="Effective to date")


class RosterEntryResponse(RosterEntryBase):
    """Schema for roster entry response"""

    id: str = Field(..., description="Entry UUID")
    roster_submission_id: str = Field(..., description="Roster submission UUID")

    # Assignment details
    shift_id: str | None = Field(None)
    location_id: str | None = Field(None)

    # Processing status
    is_processed: bool = Field(..., description="Whether entry is processed")
    processing_error: str | None = Field(None, description="Processing error if any")

    # Effective period
    effective_from: date
    effective_to: date | None = None
    is_current: bool = Field(..., description="Whether entry is currently effective")

    # Assignment metadata
    is_manual_override: bool = Field(default=False)

    # Related information
    employee_name: str | None = Field(None, description="Employee name")
    shift_name: str | None = Field(None, description="Shift name")
    location_name: str | None = Field(None, description="Location name")

    # Timestamps
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# List and filter schemas
class RosterSubmissionListQuery(BaseModel):
    """Query parameters for roster submission list"""

    status: RosterStatus | None = Field(None, description="Filter by status")
    submitted_by_id: str | None = Field(None, description="Filter by submitter")
    start_date: date | None = Field(None, description="Filter by roster start date (from)")
    end_date: date | None = Field(None, description="Filter by roster end date (to)")
    year: int | None = Field(None, ge=2020, le=2050, description="Filter by year")
    month: int | None = Field(None, ge=1, le=12, description="Filter by month")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


class RosterEntryListQuery(BaseModel):
    """Query parameters for roster entry list"""

    roster_submission_id: str | None = Field(None, description="Filter by submission")
    employee_id: str | None = Field(None, description="Filter by employee")
    roster_date: date | None = Field(None, description="Filter by specific date")
    start_date: date | None = Field(None, description="Filter by date range (from)")
    end_date: date | None = Field(None, description="Filter by date range (to)")
    shift_id: str | None = Field(None, description="Filter by shift")
    location_id: str | None = Field(None, description="Filter by location")
    is_current: bool | None = Field(None, description="Filter by current effectiveness")
    is_week_off: bool | None = Field(None, description="Filter by week-off status")
    is_holiday: bool | None = Field(None, description="Filter by holiday status")
    skip: int = Field(default=0, ge=0, description="Number of records to skip")
    limit: int = Field(default=100, ge=1, le=1000, description="Number of records to return")


# Response wrappers
class RosterSubmissionListResponse(BaseModel):
    """Response for roster submission list"""

    submissions: list[RosterSubmissionResponse]
    total: int
    skip: int
    limit: int


class RosterEntryListResponse(BaseModel):
    """Response for roster entry list"""

    entries: list[RosterEntryResponse]
    total: int
    skip: int
    limit: int


# Shift history schemas
class ShiftHistoryEntry(BaseModel):
    """Individual shift history entry showing a change"""

    id: str = Field(..., description="Entry UUID")
    roster_submission_id: str = Field(..., description="Submission that created this entry")

    # Shift details
    shift_code: str | None = Field(None, description="Shift code assigned")
    shift_name: str | None = Field(None, description="Shift name")
    is_week_off: bool = Field(..., description="Whether this was a week-off")
    is_holiday: bool = Field(..., description="Whether this was a holiday")

    # Effective period
    effective_from: date = Field(..., description="When this shift became effective")
    effective_to: date | None = Field(None, description="When this shift ended")
    is_current: bool = Field(..., description="Whether this is the current active shift")

    # Change tracking
    change_method: str = Field(..., description="How the change was made (upload/manual)")
    is_manual_override: bool = Field(..., description="Whether this was a manual override")

    # Change metadata
    changed_by_id: str | None = Field(None, description="Who made the change")
    changed_by_name: str | None = Field(None, description="Name of person who made change")
    changed_at: datetime = Field(..., description="When the change was made")

    # Submission details
    submission_title: str | None = Field(None, description="Title of the roster submission")
    submission_method: str | None = Field(None, description="Method used for submission")

    # Replacement info
    replaced_by_submission: str | None = Field(None, description="Submission ID that replaced this")
    replaced_at: datetime | None = Field(None, description="When this was replaced")

    class Config:
        from_attributes = True


class ShiftHistoryQuery(BaseModel):
    """Query parameters for shift history"""

    employee_id: str = Field(..., description="Employee ID to get history for")
    target_date: date = Field(..., description="Specific date to get shift history for")


class ShiftHistoryResponse(BaseModel):
    """Response for shift history"""

    employee_id: str = Field(..., description="Employee ID")
    employee_name: str | None = Field(None, description="Employee name")
    target_date: date = Field(..., description="Date queried")

    # Current assignment
    current_shift: ShiftHistoryEntry | None = Field(None, description="Current active shift")

    # History of changes
    history: list[ShiftHistoryEntry] = Field(..., description="Chronological history of changes")
    total_changes: int = Field(..., description="Total number of changes for this date")

    # Summary
    first_assigned_at: datetime | None = Field(None, description="When shift was first assigned")
    last_changed_at: datetime | None = Field(None, description="When shift was last changed")

    class Config:
        from_attributes = True


# Statistics and dashboard schemas
class RosterStatistics(BaseModel):
    """Roster statistics for dashboard"""

    total_submissions: int = Field(..., description="Total roster submissions")
    pending_submissions: int = Field(..., description="Pending submissions")
    completed_submissions: int = Field(..., description="Completed submissions")
    failed_submissions: int = Field(..., description="Failed submissions")

    # Recent activity
    recent_submissions: list[RosterSubmissionResponse] = Field(
        ..., description="Recent submissions"
    )

    # Processing statistics
    avg_processing_time: float | None = Field(
        None, description="Average processing time in minutes"
    )
    success_rate: float = Field(..., description="Overall success rate percentage")

    # Employee coverage
    total_employees_covered: int = Field(..., description="Total employees with roster entries")
    active_roster_entries: int = Field(..., description="Currently active roster entries")


class EmployeeRosterSummary(BaseModel):
    """Employee roster summary"""

    employee_id: str = Field(..., description="Employee UUID")
    employee_name: str = Field(..., description="Employee name")
    current_shift: str | None = Field(None, description="Current assigned shift")
    upcoming_shifts: list[dict[str, Any]] = Field(..., description="Upcoming shift assignments")
    recent_changes: list[dict[str, Any]] = Field(..., description="Recent roster changes")


# Processing log schemas
class RosterProcessingLogResponse(BaseModel):
    """Schema for processing log response"""

    id: str = Field(..., description="Log UUID")
    roster_submission_id: str = Field(..., description="Roster submission UUID")
    step: str = Field(..., description="Processing step")
    message: str = Field(..., description="Log message")
    level: str = Field(..., description="Log level")
    context_data: dict[str, Any] | None = Field(None, description="Additional context")
    logged_at: datetime = Field(..., description="Log timestamp")

    class Config:
        from_attributes = True


# Roster Update Schemas
class RosterDayChange(BaseModel):
    """Schema for a single day's roster change"""

    from_value: str = Field(..., alias="from", description="Current value")
    to_value: str = Field(..., alias="to", description="New value")
    field: str = Field(..., description="Field being changed (e.g., 'shift_code')")

    class Config:
        populate_by_name = True


class RosterEmployeeUpdate(BaseModel):
    """Schema for employee roster updates"""

    employee_id: str = Field(..., description="Employee ID (e.g., EMPID4574)")
    employee_name: str = Field(..., description="Employee name")
    submission_id: str = Field(..., description="Roster submission UUID")
    changes: dict[str, RosterDayChange] = Field(
        ..., description="Changes by date (YYYY-MM-DD format)"
    )


class RosterUpdateRequest(BaseModel):
    """Request schema for updating roster entries"""

    changes: list[RosterEmployeeUpdate] = Field(
        ..., description="List of employee roster updates", min_items=1
    )

    class Config:
        json_schema_extra = {
            "example": {
                "changes": [
                    {
                        "employee_id": "EMPID4574",
                        "employee_name": "Ms. Nisha Malhotra",
                        "submission_id": "f85b5b65-506a-4736-89c1-d12e96a1247d",
                        "changes": {
                            "2025-08-01": {"from": "WO", "to": "General", "field": "shift_code"}
                        },
                    }
                ]
            }
        }


class RosterUpdateResult(BaseModel):
    """Result for a single roster update"""

    employee_id: str = Field(..., description="Employee ID")
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    status: str = Field(..., description="Update status: success/failed")
    message: str | None = Field(None, description="Success/error message")
    old_value: str | None = Field(None, description="Previous value")
    new_value: str | None = Field(None, description="New value")


class RosterUpdateResponse(BaseModel):
    """Response schema for roster updates"""

    submission_id: str = Field(..., description="Roster submission UUID")
    total_changes: int = Field(..., description="Total number of changes attempted")
    successful_changes: int = Field(..., description="Number of successful changes")
    failed_changes: int = Field(..., description="Number of failed changes")
    results: list[RosterUpdateResult] = Field(..., description="Detailed results")
    updated_at: datetime = Field(..., description="Update timestamp")
    updated_by: str = Field(..., description="User who made the update")


# Roster Conflict Detection Schemas
class RosterConflictEntry(BaseModel):
    """Schema for a conflicting roster entry"""

    employee_id: str = Field(..., description="Employee ID (e.g., EMPID4574)")
    employee_name: str = Field(..., description="Employee name")
    roster_date: date = Field(..., description="Conflicting date")
    existing_shift_code: str = Field(..., description="Current shift code in system")
    new_shift_code: str = Field(..., description="New shift code being submitted")
    existing_submission_id: str = Field(..., description="ID of existing submission")
    existing_submission_title: str | None = Field(None, description="Title of existing submission")
    existing_submitted_by: str | None = Field(None, description="Who submitted the existing entry")
    existing_submitted_at: datetime | None = Field(
        None, description="When existing entry was submitted"
    )


class RosterConflictCheckRequest(BaseModel):
    """Request schema for checking roster conflicts before submission"""

    roster_data: list[dict[str, Any]] = Field(
        ..., description="Roster data to check for conflicts", min_items=1
    )
    roster_start_date: date = Field(..., description="Start date of the roster period")
    roster_end_date: date = Field(..., description="End date of the roster period")

    class Config:
        json_schema_extra = {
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
                        "day_3": "WO",
                    }
                ],
                "roster_start_date": "2025-08-01",
                "roster_end_date": "2025-08-31",
            }
        }


class RosterConflictCheckResponse(BaseModel):
    """Response schema for roster conflict check"""

    has_conflicts: bool = Field(..., description="Whether conflicts were found")
    total_conflicts: int = Field(..., description="Total number of conflicting entries")
    affected_employees: int = Field(..., description="Number of employees with conflicts")
    affected_dates: int = Field(..., description="Number of unique dates with conflicts")
    conflicts: list[RosterConflictEntry] = Field(..., description="List of all conflicts found")
    conflict_summary: dict[str, Any] = Field(
        ..., description="Summary of conflicts by employee/date"
    )
    checked_at: datetime = Field(..., description="When the check was performed")
    can_proceed: bool = Field(..., description="Whether submission can proceed despite conflicts")

    class Config:
        json_schema_extra = {
            "example": {
                "has_conflicts": True,
                "total_conflicts": 3,
                "affected_employees": 2,
                "affected_dates": 2,
                "conflicts": [
                    {
                        "employee_id": "EMPID1001",
                        "employee_name": "John Doe",
                        "roster_date": "2025-08-01",
                        "existing_shift_code": "Morning",
                        "new_shift_code": "General",
                        "existing_submission_id": "uuid-123",
                        "existing_submission_title": "August Roster - Week 1",
                        "existing_submitted_by": "EMPID2001",
                        "existing_submitted_at": "2025-07-30T10:30:00Z",
                    }
                ],
                "conflict_summary": {
                    "by_employee": {
                        "EMPID1001": {"dates": ["2025-08-01", "2025-08-02"], "conflicts": 2}
                    },
                    "by_date": {
                        "2025-08-01": {"employees": ["EMPID1001", "EMPID1002"], "conflicts": 2}
                    },
                },
                "checked_at": "2025-07-30T15:45:00Z",
                "can_proceed": False,
            }
        }


# Roster Override Schemas
class RosterEmployeeDiff(BaseModel):
    """Schema for roster differences for a single employee"""

    employee_id: str = Field(..., description="Employee ID (e.g., EMPID1001)")
    employee_name: str = Field(..., description="Employee name")
    change_type: str = Field(..., description="Type of change: added, modified, or removed")
    date_changes: dict[str, dict[str, str]] = Field(..., description="Changes by date")
    total_changes: int = Field(..., description="Total number of date changes for this employee")


class RosterOverrideValidationRequest(BaseModel):
    """Request schema for roster override validation"""

    roster_data: list[dict[str, Any]] = Field(
        ..., description="New roster data to validate against existing roster", min_items=1
    )
    roster_start_date: date = Field(..., description="Start date of the roster period")
    roster_end_date: date = Field(..., description="End date of the roster period")
    title: str = Field(..., min_length=1, max_length=200, description="Title for the new roster")
    description: str | None = Field(None, description="Description of the roster override")
    location_filter: str | None = Field(None, description="Optional location filter for comparison")

    class Config:
        json_schema_extra = {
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
                        "day_1": "Night",
                        "day_2": "Night",
                        "day_3": "WO",
                    }
                ],
                "roster_start_date": "2025-08-01",
                "roster_end_date": "2025-08-31",
                "title": "Updated August Roster - Shift Changes",
                "description": "Override to change shift patterns for improved coverage",
            }
        }


class RosterOverrideValidationResponse(BaseModel):
    """Response schema for roster override validation"""

    is_valid: bool = Field(..., description="Whether the override roster is valid")
    has_changes: bool = Field(..., description="Whether there are differences from existing roster")
    can_override: bool = Field(..., description="Whether the override can proceed")

    # Validation results
    validation_summary: ValidationSummary = Field(..., description="Basic validation results")
    validation_errors: list[ValidationError] = Field(default=[], description="Validation errors")
    validation_recommendations: list[str] = Field(
        default=[], description="Validation recommendations"
    )

    # Roster comparison results
    roster_comparison: dict[str, Any] = Field(
        ..., description="Detailed comparison with existing roster"
    )
    added_employees: list[RosterEmployeeDiff] = Field(
        default=[], description="New employees not in existing roster"
    )
    modified_employees: list[RosterEmployeeDiff] = Field(
        default=[], description="Employees with shift changes"
    )
    removed_employees: list[RosterEmployeeDiff] = Field(
        default=[], description="Employees removed from roster"
    )

    # Summary statistics
    total_employees_new: int = Field(..., description="Total employees in new roster")
    total_employees_existing: int = Field(..., description="Total employees in existing roster")
    total_changes: int = Field(..., description="Total number of changes detected")
    employees_affected: int = Field(..., description="Number of employees affected by changes")

    validated_at: datetime = Field(..., description="When validation was performed")
    existing_submissions_found: list[dict[str, Any]] = Field(
        default=[], description="Found existing submissions for the date range"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "is_valid": True,
                "has_changes": True,
                "can_override": True,
                "validation_summary": {
                    "total_rows": 50,
                    "valid_rows": 50,
                    "invalid_rows": 0,
                    "total_errors": 0,
                    "is_valid": True,
                },
                "validation_errors": [],
                "validation_recommendations": [],
                "roster_comparison": {
                    "comparison_summary": "Found 15 changes across 8 employees",
                    "date_range": "2025-08-01 to 2025-08-31",
                },
                "added_employees": [],
                "modified_employees": [
                    {
                        "employee_id": "EMPID1001",
                        "employee_name": "John Doe",
                        "change_type": "modified",
                        "date_changes": {
                            "2025-08-01": {"old": "Morning", "new": "Night"},
                            "2025-08-02": {"old": "Morning", "new": "Night"},
                        },
                        "total_changes": 2,
                    }
                ],
                "removed_employees": [],
                "total_employees_new": 50,
                "total_employees_existing": 45,
                "total_changes": 15,
                "employees_affected": 8,
                "validated_at": "2025-08-09T10:30:00Z",
                "existing_submissions_found": [
                    {
                        "id": "uuid-123",
                        "title": "August Roster - Original",
                        "submitted_by": "EMPID2001",
                        "submitted_at": "2025-07-30T10:00:00Z",
                    }
                ],
            }
        }


class RosterOverrideConfirmRequest(BaseModel):
    """Request schema for confirming roster override"""

    validation_token: str = Field(..., description="Token from validation response for security")
    roster_data: list[dict[str, Any]] = Field(..., description="Validated roster data")
    title: str = Field(..., min_length=1, max_length=200, description="Title for the override")
    description: str | None = Field(None, description="Description of the override")
    roster_start_date: date = Field(..., description="Start date of the roster period")
    roster_end_date: date = Field(..., description="End date of the roster period")
    week_off_config: list[str] = Field(default=[], description="Week-off configuration")

    # Override options
    notify_employees: bool = Field(default=True, description="Whether to notify affected employees")
    override_reason: str | None = Field(None, description="Reason for overriding existing roster")
    effective_immediately: bool = Field(
        default=True, description="Whether changes take effect immediately"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "validation_token": "abc123def456",
                "roster_data": [
                    {
                        "SL_NO": 1,
                        "EMP_ID": "EMPID1001",
                        "NAME": "John Doe",
                        "day_1": "Night",
                        "day_2": "Night",
                    }
                ],
                "title": "Updated August Roster - Shift Changes",
                "description": "Override to change shift patterns for improved coverage",
                "roster_start_date": "2025-08-01",
                "roster_end_date": "2025-08-31",
                "notify_employees": True,
                "override_reason": "Operational requirement for increased night shift coverage",
                "effective_immediately": True,
            }
        }


class RosterOverrideConfirmResponse(BaseModel):
    """Response schema for confirmed roster override"""

    success: bool = Field(..., description="Whether the override was successful")
    submission_id: str = Field(..., description="ID of the new roster submission")
    submission_title: str = Field(..., description="Title of the new submission")

    # Processing results
    total_entries_processed: int = Field(..., description="Total roster entries processed")
    successful_entries: int = Field(..., description="Successfully processed entries")
    failed_entries: int = Field(..., description="Failed entries")

    # Override details
    employees_affected: int = Field(..., description="Number of employees affected")
    existing_entries_replaced: int = Field(..., description="Number of existing entries replaced")
    new_entries_created: int = Field(..., description="Number of new entries created")

    # Audit information
    processed_at: datetime = Field(..., description="When the override was processed")
    processed_by: str = Field(..., description="Who processed the override")
    notifications_sent: int = Field(default=0, description="Number of employee notifications sent")

    # Results
    processing_logs: list[str] = Field(default=[], description="Processing log messages")
    audit_log_id: str | None = Field(None, description="ID of the audit log entry")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "submission_id": "uuid-456",
                "submission_title": "Updated August Roster - Shift Changes",
                "total_entries_processed": 150,
                "successful_entries": 150,
                "failed_entries": 0,
                "employees_affected": 8,
                "existing_entries_replaced": 15,
                "new_entries_created": 135,
                "processed_at": "2025-08-09T10:45:00Z",
                "processed_by": "EMPID3001",
                "notifications_sent": 8,
                "processing_logs": [
                    "Started roster override processing",
                    "Validated 150 roster entries",
                    "Replaced 15 existing entries",
                    "Created 135 new entries",
                    "Sent notifications to 8 employees",
                    "Override completed successfully",
                ],
                "audit_log_id": "audit-789",
            }
        }
