from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from uuid import UUID
import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, or_, select

from src.db.database import get_async_session
from src.api.v1.dependencies.auth import get_current_user
from src.models.employee import Employee
from src.models.shift import Shift
from src.models.location import Location
from src.models.leave import Holiday, HolidayType
from src.models.roster import RosterSubmission, RosterEntry, RosterStatus
from src.services.roster_service import RosterService
from src.schemas.roster_schemas import (
    RosterValidationRequest, 
    RosterValidationResponse, 
    RosterMappingRequest,
    ValidationError,
    ValidationSummary,
    # Enhanced schemas
    RosterMappingRequestEnhanced,
    RosterSubmissionResponse,
    RosterSubmissionListQuery,
    RosterSubmissionListResponse,
    RosterEntryResponse,
    RosterEntryListQuery,
    RosterEntryListResponse,
    RosterStatistics,
    EmployeeRosterSummary
)

router = APIRouter(prefix="/roster", tags=["roster"])


@router.get("/test")
async def test_roster_endpoint():
    """Simple test endpoint to verify roster routes are working"""
    return {
        "status": "success",
        "message": "Roster endpoint is accessible",
        "timestamp": datetime.utcnow(),
        "endpoints": [
            "/roster/test",
            "/roster/validate", 
            "/roster/map-shifts",
            "/roster/validation-schema"
        ]
    }


@router.post("/validate", response_model=RosterValidationResponse)
async def validate_roster_data(
    request: RosterValidationRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Validate roster data against existing employees, shifts, and locations.
    
    This endpoint:
    1. Validates employee IDs exist in the system
    2. Validates shift codes are valid
    3. Validates locations exist
    4. Returns detailed validation results with recommendations
    """
    
    # Check user permissions (HR or Manager only)
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions."
        )
    
    validation_errors = []
    recommendations = []
    valid_rows = 0
    total_rows = len(request.roster_data)
    
    # Get all existing employee IDs for batch validation
    employee_result = await db.execute(
        select(Employee.employee_id).where(Employee.is_active == True)
    )
    existing_employee_ids = set(employee_result.scalars().all())
    
    # Get all valid shift codes
    shift_result = await db.execute(
        select(Shift.code).where(and_(Shift.is_active == True, Shift.code.isnot(None)))
    )
    valid_shift_codes = set(shift_result.scalars().all())
    
    # Add common shift codes that might not be in DB yet
    valid_shift_codes.update(['General', 'Morning', 'Afternoon', 'Night', 'WO', 'Holiday', 'Comp OFF', ''])
    
    # Get all valid location codes
    location_result = await db.execute(
        select(Location.location_code).where(Location.is_active == True)
    )
    valid_location_codes = set(location_result.scalars().all())
    
    # Helper function to parse Excel date headers
    def parse_date_from_header(header_value):
        """Parse date from Excel header (could be serial number or string)"""
        try:
            # If it's a number (Excel serial date)
            if isinstance(header_value, (int, float)):
                # Excel serial date: days since 1899-12-30
                excel_epoch = datetime(1899, 12, 30)
                return excel_epoch + timedelta(days=int(header_value))
            
            # If it's already a datetime
            if isinstance(header_value, datetime):
                return header_value.date()
            
            # Try to parse as string
            if isinstance(header_value, str):
                # Try common date formats
                for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%b %d", "%d-%b"]:
                    try:
                        parsed = datetime.strptime(header_value.strip(), fmt)
                        return parsed.date()
                    except ValueError:
                        continue
                        
        except Exception:
            pass
        return None
    
    # Get roster date range from the data structure
    roster_dates = []
    for field_name in request.roster_data[0].keys() if request.roster_data else []:
        if field_name.startswith('day_'):
            # Extract date from the original header if available
            # For now, we'll assume dates are sequential from today
            day_num = int(field_name.split('_')[1])
            roster_date = date.today() + timedelta(days=day_num - 1)
            roster_dates.append(roster_date)
    
    current_date = date.today()
    invalid_dates = [d for d in roster_dates if d < current_date]
    
    # Add date validation error if any dates are in the past
    if invalid_dates:
        validation_errors.append(ValidationError(
            row_number=0,  # General error not tied to specific row
            field="roster_dates",
            error=f"Roster contains dates in the past: {', '.join(str(d) for d in invalid_dates[:3])}{'...' if len(invalid_dates) > 3 else ''}",
            current_value=str(invalid_dates[0]) if invalid_dates else None,
            suggested_value=f"Use dates from {current_date} onwards"
        ))
        recommendations.append(f"All roster dates must be greater than or equal to today's date ({current_date})")

    # Process each row
    for row_index, row_data in enumerate(request.roster_data, 1):
        row_errors = []
        
        # Validate Employee ID
        employee_id = row_data.get('EMP_ID', '').strip()
        if not employee_id:
            row_errors.append(f"Employee ID is required")
        elif employee_id not in existing_employee_ids:
            row_errors.append(f"Employee ID '{employee_id}' not found in system")
            recommendations.append(f"Employee '{employee_id}' needs to be created in the system before roster assignment")
        
        # Validate Location
        location = row_data.get('Location', '').strip()
        if not location:
            row_errors.append(f"Location is required")
        elif location not in valid_location_codes:
            row_errors.append(f"Location '{location}' is not valid")
            recommendations.append(f"Valid locations are: {', '.join(sorted(valid_location_codes))}")
        
        # Validate shift assignments (all day_* fields)
        shift_errors = []
        invalid_shifts = set()
        
        for field_name, shift_value in row_data.items():
            if field_name.startswith('day_') and shift_value:
                shift_code = str(shift_value).strip()
                if shift_code and shift_code not in valid_shift_codes:
                    shift_errors.append(f"Invalid shift code '{shift_code}' in {field_name}")
                    invalid_shifts.add(shift_code)
        
        if shift_errors:
            row_errors.extend(shift_errors)
            # Add specific recommendation for invalid shifts
            if invalid_shifts:
                recommendations.append(f"Invalid shift codes found: {', '.join(invalid_shifts)}. Valid codes are: {', '.join(sorted([s for s in valid_shift_codes if s]))}")
        
        # Add row errors to main error list
        if row_errors:
            for error in row_errors:
                validation_errors.append(ValidationError(
                    row_number=row_index,
                    field=None,
                    error=error,
                    current_value=None,
                    suggested_value=None
                ))
        else:
            valid_rows += 1
    
    # Remove duplicate recommendations
    recommendations = list(set(recommendations))
    
    # Create validation summary
    summary = ValidationSummary(
        total_rows=total_rows,
        valid_rows=valid_rows,
        invalid_rows=total_rows - valid_rows,
        total_errors=len(validation_errors),
        is_valid=len(validation_errors) == 0
    )
    
    return RosterValidationResponse(
        is_valid=summary.is_valid,
        summary=summary,
        errors=validation_errors,
        recommendations=recommendations,
        validated_at=datetime.utcnow()
    )


@router.post("/submit", response_model=RosterSubmissionResponse)
async def submit_roster(
    request: RosterMappingRequestEnhanced,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Submit validated roster data and create roster submission with entries.
    
    This endpoint processes the validated roster data and creates permanent records.
    """
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions."
        )
    
    try:
        service = RosterService(db)
        submission = await service.process_roster_submission(request, current_user.id)
        
        return RosterSubmissionResponse(
            id=str(submission.id),
            title=submission.title,
            description=submission.description,
            roster_start_date=submission.roster_start_date,
            roster_end_date=submission.roster_end_date,
            status=submission.status,
            original_filename=submission.original_filename,
            file_size=submission.file_size,
            total_rows=submission.total_rows,
            total_employees=submission.total_employees,
            successful_entries=submission.successful_entries,
            failed_entries=submission.failed_entries,
            processing_success_rate=submission.processing_success_rate,
            duration_days=submission.duration_days,
            week_off_config=submission.week_off_config,
            submitted_at=submission.submitted_at,
            processed_at=submission.processed_at,
            created_at=submission.created_at,
            updated_at=submission.updated_at,
            submitted_by_id=str(submission.submitted_by_id),
            submitted_by_name=submission.submitted_by.full_name if submission.submitted_by else None,
            processed_by_id=str(submission.processed_by_id) if submission.processed_by_id else None,
            processed_by_name=submission.processed_by.full_name if submission.processed_by else None,
            validation_errors=submission.validation_errors,
            processing_logs=submission.processing_logs
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit roster: {str(e)}"
        )


@router.post("/map-shifts")
async def map_roster_shifts(
    request: RosterMappingRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Map validated roster data to employee shift assignments (legacy endpoint).
    
    This endpoint is maintained for backward compatibility.
    For new implementations, use /submit endpoint instead.
    """
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions."
        )
    
    try:
        # For backward compatibility, create a basic submission
        enhanced_request = RosterMappingRequestEnhanced(
            roster_data=request.roster_data,
            title=f"Roster Submission - {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            description=request.notes if hasattr(request, 'notes') else None,
            roster_start_date=date.today(),
            roster_end_date=date.today() + timedelta(days=30),  # Default 30-day period
            week_off_config=[],
            effective_from=date.today(),
            notes=request.notes if hasattr(request, 'notes') else None
        )
        
        service = RosterService(db)
        submission = await service.process_roster_submission(enhanced_request, current_user.id)
        
        return {
            "success": True,
            "message": f"Successfully processed roster for {submission.total_employees} employees",
            "submission_id": str(submission.id),
            "status": submission.status.value,
            "successful_entries": submission.successful_entries,
            "failed_entries": submission.failed_entries,
            "mapped_at": submission.processed_at or submission.submitted_at,
            "mapped_by": current_user.employee_id
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to map roster shifts: {str(e)}"
        )


@router.get("/validation-schema")
async def get_validation_schema(
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Get current validation schema with valid values for dropdowns.
    """
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions."
        )
    
    # Get valid shift codes
    shift_result = await db.execute(select(Shift.code).where(and_(Shift.is_active == True, Shift.code.isnot(None))))
    shift_codes = list(shift_result.scalars().all())
    shift_codes.extend(['General', 'Morning', 'Afternoon', 'Night', 'WO', 'Holiday', 'Comp OFF', ''])
    
    # Get valid locations
    location_result = await db.execute(select(Location.location_code).where(Location.is_active == True))
    location_codes = list(location_result.scalars().all())
    
    # Get sample employee IDs (first 10 for reference)
    employee_result = await db.execute(
        select(Employee.employee_id).where(Employee.is_active == True).limit(10)
    )
    sample_employee_ids = list(employee_result.scalars().all())
    
    return {
        "valid_shift_codes": sorted(list(set(shift_codes))),
        "valid_location_codes": sorted(location_codes),
        "sample_employee_ids": sample_employee_ids,
        "required_fields": [
            "SL_NO", "CLIENT", "EMP_ID", "Location", "Department", "Role", "NAME"
        ],
        "updated_at": datetime.utcnow()
    }


@router.get("/holidays")
async def get_holidays_for_roster(
    location_id: Optional[str] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Get holidays for roster management reference.
    
    This endpoint helps managers see applicable holidays while assigning shifts.
    Returns holidays based on the manager's location context if no location is specified.
    """
    
    # Check user permissions (Manager or HR only)
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions."
        )
    
    # Build query conditions
    conditions = [Holiday.is_active == True]
    
    # Default to current year if not specified
    if year is None:
        year = date.today().year
    conditions.append(Holiday.holiday_date >= date(year, 1, 1))
    conditions.append(Holiday.holiday_date <= date(year, 12, 31))
    
    # Filter by month if specified
    if month:
        conditions.append(Holiday.holiday_date >= date(year, month, 1))
        if month == 12:
            conditions.append(Holiday.holiday_date <= date(year, 12, 31))
        else:
            next_month = date(year, month + 1, 1)
            conditions.append(Holiday.holiday_date < next_month)
    
    # Location filtering
    if location_id:
        # Show holidays for specific location + company-wide holidays
        conditions.append(
            or_(
                Holiday.location_id.is_(None),  # Company-wide holidays
                Holiday.location_id == location_id  # Location-specific holidays
            )
        )
    else:
        # Use manager's work location if available, otherwise show company-wide only
        manager_location = current_user.work_location_id
        if manager_location:
            conditions.append(
                or_(
                    Holiday.location_id.is_(None),  # Company-wide holidays
                    Holiday.location_id == manager_location  # Manager's location holidays
                )
            )
        else:
            # Show only company-wide holidays
            conditions.append(Holiday.location_id.is_(None))
    
    # Execute query
    query = select(Holiday).where(and_(*conditions)).order_by(Holiday.holiday_date)
    result = await db.execute(query)
    holidays = result.scalars().all()
    
    # Format response for roster context
    holiday_list = []
    for holiday in holidays:
        # Calculate days until/since holiday
        today = date.today()
        days_diff = (holiday.holiday_date - today).days
        
        if days_diff > 0:
            days_text = f"in {days_diff} days"
        elif days_diff == 0:
            days_text = "today"
        else:
            days_text = f"{abs(days_diff)} days ago"
        
        holiday_list.append({
            "holiday_id": str(holiday.holiday_id),
            "name": holiday.name,
            "date": holiday.holiday_date.isoformat(),
            "formatted_date": holiday.holiday_date.strftime("%A, %B %d, %Y"),
            "type": holiday.type.value,
            "is_mandatory": holiday.type == HolidayType.ALL,
            "is_optional": holiday.type == HolidayType.OPTIONAL,
            "location_specific": holiday.location_id is not None,
            "days_from_today": days_diff,
            "days_text": days_text,
            "description": holiday.description,
            "is_recurring": holiday.is_recurring
        })
    
    # Group holidays by month for better organization
    monthly_holidays = {}
    for holiday in holiday_list:
        month_key = holiday["date"][:7]  # YYYY-MM
        month_name = date.fromisoformat(holiday["date"]).strftime("%B %Y")
        
        if month_key not in monthly_holidays:
            monthly_holidays[month_key] = {
                "month": month_name,
                "holidays": []
            }
        monthly_holidays[month_key]["holidays"].append(holiday)
    
    return {
        "holidays": holiday_list,
        "monthly_grouped": monthly_holidays,
        "summary": {
            "total_holidays": len(holiday_list),
            "mandatory_holidays": len([h for h in holiday_list if h["is_mandatory"]]),
            "optional_holidays": len([h for h in holiday_list if h["is_optional"]]),
            "company_wide": len([h for h in holiday_list if not h["location_specific"]]),
            "location_specific": len([h for h in holiday_list if h["location_specific"]]),
            "year": year,
            "month": month,
            "location_context": str(location_id) if location_id else str(current_user.work_location_id)
        },
        "filters_applied": {
            "year": year,
            "month": month,
            "location_id": location_id or str(current_user.work_location_id) if current_user.work_location_id else None
        },
        "retrieved_at": datetime.utcnow()
    }


# Roster History and Management Endpoints

@router.get("/submissions", response_model=RosterSubmissionListResponse)
async def get_roster_submissions(
    status: Optional[RosterStatus] = None,
    submitted_by_id: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Get roster submission history with filtering.
    
    This endpoint allows managers and HR to view their roster submission history.
    """
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions."
        )
    
    service = RosterService(db)
    query_params = RosterSubmissionListQuery(
        status=status,
        submitted_by_id=submitted_by_id,
        start_date=start_date,
        end_date=end_date,
        year=year,
        month=month,
        skip=skip,
        limit=limit
    )
    
    submissions, total = await service.get_roster_submissions(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin
    )
    
    submission_responses = []
    for submission in submissions:
        submission_responses.append(RosterSubmissionResponse(
            id=str(submission.id),
            title=submission.title,
            description=submission.description,
            roster_start_date=submission.roster_start_date,
            roster_end_date=submission.roster_end_date,
            status=submission.status,
            original_filename=submission.original_filename,
            file_size=submission.file_size,
            total_rows=submission.total_rows,
            total_employees=submission.total_employees,
            successful_entries=submission.successful_entries,
            failed_entries=submission.failed_entries,
            processing_success_rate=submission.processing_success_rate,
            duration_days=submission.duration_days,
            week_off_config=submission.week_off_config,
            submitted_at=submission.submitted_at,
            processed_at=submission.processed_at,
            created_at=submission.created_at,
            updated_at=submission.updated_at,
            submitted_by_id=str(submission.submitted_by_id),
            submitted_by_name=submission.submitted_by.full_name if submission.submitted_by else None,
            processed_by_id=str(submission.processed_by_id) if submission.processed_by_id else None,
            processed_by_name=submission.processed_by.full_name if submission.processed_by else None,
            validation_errors=submission.validation_errors,
            processing_logs=submission.processing_logs
        ))
    
    return RosterSubmissionListResponse(
        submissions=submission_responses,
        total=total,
        skip=skip,
        limit=limit
    )


@router.get("/submissions/{submission_id}", response_model=RosterSubmissionResponse)
async def get_roster_submission(
    submission_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get specific roster submission details."""
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions."
        )
    
    service = RosterService(db)
    submission = await service.get_roster_submission(UUID(submission_id))
    
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Roster submission not found"
        )
    
    # Access control: non-HR users can only see their own submissions
    if not (current_user.is_hr or current_user.is_admin):
        if submission.submitted_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own submissions."
            )
    
    return RosterSubmissionResponse(
        id=str(submission.id),
        title=submission.title,
        description=submission.description,
        roster_start_date=submission.roster_start_date,
        roster_end_date=submission.roster_end_date,
        status=submission.status,
        original_filename=submission.original_filename,
        file_size=submission.file_size,
        total_rows=submission.total_rows,
        total_employees=submission.total_employees,
        successful_entries=submission.successful_entries,
        failed_entries=submission.failed_entries,
        processing_success_rate=submission.processing_success_rate,
        duration_days=submission.duration_days,
        week_off_config=submission.week_off_config,
        submitted_at=submission.submitted_at,
        processed_at=submission.processed_at,
        created_at=submission.created_at,
        updated_at=submission.updated_at,
        submitted_by_id=str(submission.submitted_by_id),
        submitted_by_name=submission.submitted_by.full_name if submission.submitted_by else None,
        processed_by_id=str(submission.processed_by_id) if submission.processed_by_id else None,
        processed_by_name=submission.processed_by.full_name if submission.processed_by else None,
        validation_errors=submission.validation_errors,
        processing_logs=submission.processing_logs
    )


@router.get("/entries", response_model=RosterEntryListResponse)
async def get_roster_entries(
    roster_submission_id: Optional[str] = None,
    employee_id: Optional[str] = None,
    roster_date: Optional[date] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    shift_id: Optional[str] = None,
    location_id: Optional[str] = None,
    is_current: Optional[bool] = None,
    is_week_off: Optional[bool] = None,
    is_holiday: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get roster entries with filtering."""
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        # Regular employees can only see their own entries
        if employee_id and UUID(employee_id) != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own roster entries."
            )
        # Force employee_id to current user for regular employees
        employee_id = str(current_user.id)
    
    service = RosterService(db)
    query_params = RosterEntryListQuery(
        roster_submission_id=roster_submission_id,
        employee_id=employee_id,
        roster_date=roster_date,
        start_date=start_date,
        end_date=end_date,
        shift_id=shift_id,
        location_id=location_id,
        is_current=is_current,
        is_week_off=is_week_off,
        is_holiday=is_holiday,
        skip=skip,
        limit=limit
    )
    
    entries, total = await service.get_roster_entries(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin
    )
    
    entry_responses = []
    for entry in entries:
        entry_responses.append(RosterEntryResponse(
            id=str(entry.id),
            roster_submission_id=str(entry.roster_submission_id),
            employee_id=str(entry.employee_id),
            roster_date=entry.roster_date,
            shift_code=entry.shift_code,
            shift_id=str(entry.shift_id) if entry.shift_id else None,
            location_id=str(entry.location_id) if entry.location_id else None,
            is_processed=entry.is_processed,
            processing_error=entry.processing_error,
            effective_from=entry.effective_from,
            effective_to=entry.effective_to,
            is_current=entry.is_current,
            is_week_off=entry.is_week_off,
            is_holiday=entry.is_holiday,
            is_manual_override=entry.is_manual_override,
            employee_name=entry.employee.full_name if entry.employee else None,
            shift_name=entry.shift.name if entry.shift else None,
            location_name=entry.location.name if entry.location else None,
            created_at=entry.created_at,
            updated_at=entry.updated_at
        ))
    
    return RosterEntryListResponse(
        entries=entry_responses,
        total=total,
        skip=skip,
        limit=limit
    )


@router.get("/statistics", response_model=Dict)
async def get_roster_statistics(
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get roster statistics for dashboard."""
    
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions."
        )
    
    service = RosterService(db)
    stats = await service.get_roster_statistics(
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin
    )
    
    return stats


@router.get("/employee/{employee_id}/current-shift")
async def get_employee_current_shift(
    employee_id: str,
    target_date: Optional[date] = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get employee's current shift assignment."""
    
    employee_uuid = UUID(employee_id)
    
    # Access control: employees can only see their own shifts
    # HR and managers can see any employee's shifts
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        if employee_uuid != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own shift assignments."
            )
    
    service = RosterService(db)
    entry = await service.get_employee_current_shift(employee_uuid, target_date)
    
    if not entry:
        return {
            "employee_id": employee_id,
            "date": target_date or date.today(),
            "shift": None,
            "message": "No shift assignment found for this date"
        }
    
    return {
        "employee_id": employee_id,
        "date": entry.roster_date,
        "shift": {
            "id": str(entry.shift_id) if entry.shift_id else None,
            "code": entry.shift_code,
            "name": entry.shift.name if entry.shift else entry.shift_code,
            "is_week_off": entry.is_week_off,
            "is_holiday": entry.is_holiday
        },
        "location": {
            "id": str(entry.location_id) if entry.location_id else None,
            "name": entry.location.name if entry.location else None
        },
        "submission": {
            "id": str(entry.roster_submission_id),
            "title": entry.roster_submission.title if entry.roster_submission else None
        },
        "effective_period": {
            "from": entry.effective_from,
            "to": entry.effective_to
        }
    }


@router.get("/employee/shift-schedule")
async def get_employee_shift_schedule(
    month: Optional[int] = None,
    year: Optional[int] = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """
    Get employee's shift schedule for the specified month.
    Date range: 21st of previous month to 20th of specified month.
    If no month/year specified, uses current month.
    """
    
    # Default to current month/year if not specified
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
    
    # Calculate date range: 21st of previous month to 20th of specified month
    if month == 1:
        start_date = date(year - 1, 12, 21)  # Previous year December
    else:
        start_date = date(year, month - 1, 21)  # Previous month
    
    end_date = date(year, month, 20)  # 20th of specified month
    
    # Get roster entries for the employee in the date range
    service = RosterService(db)
    query_params = RosterEntryListQuery(
        employee_id=str(current_user.id),
        start_date=start_date,
        end_date=end_date,
        skip=0,
        limit=1000  # Large limit to get all entries in the range
    )
    
    entries, total = await service.get_roster_entries(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=False  # Employee view
    )
    
    # Create a map of date to roster entry for easy lookup
    roster_map = {}
    for entry in entries:
        roster_map[entry.roster_date] = entry
    
    # Generate complete schedule for the date range
    schedule = []
    current_date = start_date
    
    while current_date <= end_date:
        entry = roster_map.get(current_date)
        
        if entry:
            # Has roster entry
            schedule_day = {
                "date": current_date.isoformat(),
                "day_name": current_date.strftime("%a"),  # Mon, Tue, etc.
                "day_number": current_date.day,
                "month_name": current_date.strftime("%B"),
                "is_working_day": not (entry.is_week_off or entry.is_holiday),
                "shift_code": entry.shift_code,
                "shift_name": entry.shift.name if entry.shift else entry.shift_code,
                "shift_timings": None,  # Will be populated from shift details
                "is_week_off": entry.is_week_off,
                "is_holiday": entry.is_holiday,
                "location": entry.location.name if entry.location else None,
                "has_roster_entry": True
            }
            
            # Get shift timings if available
            if entry.shift:
                start_time = entry.shift.start_time.strftime("%I:%M %p") if entry.shift.start_time else None
                end_time = entry.shift.end_time.strftime("%I:%M %p") if entry.shift.end_time else None
                if start_time and end_time:
                    schedule_day["shift_timings"] = f"{start_time} – {end_time}"
        
        else:
            # No roster entry - determine if it's weekend or working day
            is_weekend = current_date.weekday() in [5, 6]  # Saturday=5, Sunday=6
            
            schedule_day = {
                "date": current_date.isoformat(),
                "day_name": current_date.strftime("%a"),
                "day_number": current_date.day,
                "month_name": current_date.strftime("%B"),
                "is_working_day": not is_weekend,
                "shift_code": "WO" if is_weekend else None,
                "shift_name": "Week Off" if is_weekend else "No Schedule",
                "shift_timings": None,
                "is_week_off": is_weekend,
                "is_holiday": False,
                "location": None,
                "has_roster_entry": False
            }
        
        schedule.append(schedule_day)
        current_date += timedelta(days=1)
    
    return {
        "employee_id": str(current_user.id),
        "employee_name": current_user.full_name,
        "month": month,
        "year": year,
        "period": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "description": f"21st {start_date.strftime('%B %Y')} to 20th {end_date.strftime('%B %Y')}"
        },
        "schedule": schedule,
        "summary": {
            "total_days": len(schedule),
            "working_days": len([d for d in schedule if d["is_working_day"]]),
            "week_offs": len([d for d in schedule if d["is_week_off"]]),
            "holidays": len([d for d in schedule if d["is_holiday"]]),
            "scheduled_days": len([d for d in schedule if d["has_roster_entry"]]),
            "unscheduled_days": len([d for d in schedule if not d["has_roster_entry"]])
        },
        "retrieved_at": datetime.utcnow()
    }