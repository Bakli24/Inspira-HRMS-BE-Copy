import json
import os
from datetime import date, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.core.config import get_settings
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.leave import Holiday, HolidayType
from src.models.location import Location
from src.models.roster import RosterStatus
from src.models.shift import Shift
from src.schemas.roster_schemas import (  # Enhanced schemas; Override schemas
    RosterConflictCheckRequest,
    RosterConflictCheckResponse,
    RosterEmployeeDiff,
    RosterEntryListQuery,
    RosterEntryListResponse,
    RosterEntryResponse,
    RosterMappingRequest,
    RosterMappingRequestEnhanced,
    RosterOverrideConfirmRequest,
    RosterOverrideConfirmResponse,
    RosterOverrideValidationRequest,
    RosterOverrideValidationResponse,
    RosterSubmissionListQuery,
    RosterSubmissionListResponse,
    RosterSubmissionResponse,
    RosterUpdateRequest,
    RosterUpdateResponse,
    RosterValidationRequest,
    RosterValidationResponse,
    ShiftHistoryQuery,
    ShiftHistoryResponse,
    ValidationError,
    ValidationSummary,
)
from src.services.roster_service import RosterService
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/roster", tags=["roster"])


@router.get("/test")
@handle_service_errors
async def test_roster_endpoint():
    """Simple test endpoint to verify roster routes are working"""
    test_data = {
        "status": "success",
        "timestamp": datetime.utcnow(),
        "endpoints": [
            "/roster/test",
            "/roster/validate",
            "/roster/map-shifts",
            "/roster/validation-schema",
        ],
    }
    return APIResponse.success(data=test_data, message="Roster endpoint is accessible")


@router.post("/validate", response_model=RosterValidationResponse)
async def validate_roster_data(
    request: RosterValidationRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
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
            detail="Access denied. This feature requires HR or Manager permissions.",
        )

    validation_errors = []
    recommendations = []
    valid_rows = 0
    total_rows = len(request.roster_data)

    # Access Control: Validate manager access to employees in roster data
    # Extract unique employee IDs from roster data
    employee_ids_in_roster = list(set(
        row.get("EMP_ID", "").strip()
        for row in request.roster_data
        if row.get("EMP_ID", "").strip()
    ))

    # Validate manager access if not HR/Admin
    if not (current_user.is_hr or current_user.is_admin):
        # Get all direct reportees for this manager
        if current_user.is_manager:
            direct_reportees_result = await db.execute(
                select(Employee.employee_id).where(
                    and_(
                        Employee.manager_l1_id == current_user.id,
                        Employee.is_active == True
                    )
                )
            )
            manager_reportee_ids = set(direct_reportees_result.scalars().all())

            # Check which employee IDs are not in manager's direct reports
            invalid_employee_ids = [
                emp_id for emp_id in employee_ids_in_roster
                if emp_id not in manager_reportee_ids
            ]

            if invalid_employee_ids:
                validation_errors.append(
                    ValidationError(
                        row_number=0,
                        field="manager_access",
                        error=f"Access denied. Managers can only manage rosters for their direct reportees. Invalid employees: {', '.join(invalid_employee_ids)}",
                        current_value=None,
                        suggested_value="Remove employees that are not your direct reportees from the roster",
                    )
                )
                recommendations.append(
                    f"As a manager, you can only upload rosters for your direct reportees. Please remove these employees: {', '.join(invalid_employee_ids)}"
                )
        else:
            # Regular employees cannot manage rosters for others
            validation_errors.append(
                ValidationError(
                    row_number=0,
                    field="user_permissions",
                    error="Access denied. You do not have permission to manage rosters for other employees.",
                    current_value=None,
                    suggested_value="Contact HR or your manager to upload rosters",
                )
            )

    # Get all existing employee IDs for batch validation
    employee_result = await db.execute(
        select(Employee.employee_id).where(Employee.is_active == True)
    )
    existing_employee_ids = set(employee_result.scalars().all())

    # Get all valid shift codes from database only
    shift_result = await db.execute(
        select(Shift.code).where(and_(Shift.is_active == True, Shift.code.isnot(None)))
    )
    valid_shift_codes = set(shift_result.scalars().all())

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
        if field_name.startswith("day_"):
            # Extract date from the original header if available
            # For now, we'll assume dates are sequential from today
            day_num = int(field_name.split("_")[1])
            roster_date = date.today() + timedelta(days=day_num - 1)
            roster_dates.append(roster_date)

    current_date = date.today()
    invalid_dates = [d for d in roster_dates if d < current_date]

    # Add date validation error if any dates are in the past
    if invalid_dates:
        validation_errors.append(
            ValidationError(
                row_number=0,  # General error not tied to specific row
                field="roster_dates",
                error=f"Roster contains dates in the past: {', '.join(str(d) for d in invalid_dates[:3])}{'...' if len(invalid_dates) > 3 else ''}",
                current_value=str(invalid_dates[0]) if invalid_dates else None,
                suggested_value=f"Use dates from {current_date} onwards",
            )
        )
        recommendations.append(
            f"All roster dates must be greater than or equal to today's date ({current_date})"
        )

    # Process each row
    for row_index, row_data in enumerate(request.roster_data, 1):
        row_errors = []

        # Validate Employee ID
        employee_id = row_data.get("EMP_ID", "").strip()
        if not employee_id:
            row_errors.append("Employee ID is required")
        elif employee_id not in existing_employee_ids:
            row_errors.append(f"Employee ID '{employee_id}' not found in system")
            recommendations.append(
                f"Employee '{employee_id}' needs to be created in the system before roster assignment"
            )


        # Validate shift assignments (all day_* fields)
        shift_errors = []
        invalid_shifts = set()
        empty_shift_fields = []

        for field_name, shift_value in row_data.items():
            if field_name.startswith("day_"):
                # Check for empty or missing shift assignments
                if not shift_value or str(shift_value).strip() == "":
                    empty_shift_fields.append(field_name)
                else:
                    shift_code = str(shift_value).strip()
                    if shift_code not in valid_shift_codes:
                        shift_errors.append(f"Invalid shift code '{shift_code}' in {field_name}")
                        invalid_shifts.add(shift_code)

        # Add errors for empty shift fields
        if empty_shift_fields:
            shift_errors.append(f"Missing shift assignments in: {', '.join(empty_shift_fields)}")
            recommendations.append(
                f"All day fields must have valid shift assignments. Empty fields found in row {row_index}: {', '.join(empty_shift_fields)}"
            )

        if shift_errors:
            row_errors.extend(shift_errors)
            # Add specific recommendation for invalid shifts
            if invalid_shifts:
                recommendations.append(
                    f"Invalid shift codes found: {', '.join(invalid_shifts)}. Valid codes are: {', '.join(sorted([s for s in valid_shift_codes if s]))}"
                )

        # Add row errors to main error list
        if row_errors:
            for error in row_errors:
                validation_errors.append(
                    ValidationError(
                        row_number=row_index,
                        field=None,
                        error=error,
                        current_value=None,
                        suggested_value=None,
                    )
                )
        else:
            valid_rows += 1

    # Remove duplicate recommendations
    recommendations = list(set(recommendations))

    # Check for night shift violations
    night_shift_violations = []

    # Determine roster dates - use provided dates or infer from roster data
    roster_start_date = request.roster_start_date
    roster_end_date = request.roster_end_date

    # If dates not provided, try to infer from the roster data structure
    if not roster_start_date or not roster_end_date:
        # Find the maximum day number in the roster data to determine period length
        max_day = 0
        for row in request.roster_data:
            for key in row.keys():
                if key.startswith("day_"):
                    try:
                        day_num = int(key.split("_")[1])
                        max_day = max(max_day, day_num)
                    except (ValueError, IndexError):
                        continue

        if max_day > 0:
            # Default to current month start if not provided
            if not roster_start_date:
                today = date.today()
                roster_start_date = date(today.year, today.month, 1)

            if not roster_end_date:
                roster_end_date = roster_start_date + timedelta(days=max_day - 1)

    # Perform night shift validation if we have valid dates
    if roster_start_date and roster_end_date:
        try:
            from src.schemas.roster_schemas import RosterConflictCheckRequest

            # Create conflict check request for night shift validation
            conflict_request = RosterConflictCheckRequest(
                roster_start_date=roster_start_date,
                roster_end_date=roster_end_date,
                roster_data=request.roster_data,
            )

            # Use roster service to check for night shift violations
            service = RosterService(db)
            night_shift_violations = await service._check_night_shift_violations(conflict_request)

            # Add night shift violations to validation errors (one per employee)
            processed_employees = set()
            for violation in night_shift_violations:
                # Skip if we've already processed this employee
                if violation.employee_id in processed_employees:
                    continue
                processed_employees.add(violation.employee_id)

                # Find the row number for this employee
                employee_row_number = None
                for idx, row in enumerate(request.roster_data):
                    if row.get("EMP_ID") == violation.employee_id:
                        employee_row_number = idx + 1  # 1-based row numbering
                        break

                validation_errors.append(
                    ValidationError(
                        row_number=employee_row_number,
                        field="night_shift_sequence",
                        error=violation.existing_submission_title,  # Contains the detailed violation message
                        current_value=f"{violation.employee_name} ({violation.employee_id})",
                        suggested_value="Reduce consecutive night shifts to maximum 6 days",
                    )
                )

        except Exception as e:
            # If night shift validation fails, add a warning but don't fail the entire validation
            recommendations.append(
                f"Warning: Night shift validation could not be completed: {str(e)}"
            )
    else:
        recommendations.append(
            "Note: Night shift validation skipped - roster dates not provided or could not be inferred"
        )

    # Create validation summary
    summary = ValidationSummary(
        total_rows=total_rows,
        valid_rows=valid_rows,
        invalid_rows=total_rows - valid_rows,
        total_errors=len(validation_errors),
        is_valid=len(validation_errors) == 0,
    )

    return RosterValidationResponse(
        is_valid=summary.is_valid,
        summary=summary,
        errors=validation_errors,
        recommendations=recommendations,
        validated_at=datetime.utcnow(),
    )


@router.post("/check-conflicts", response_model=RosterConflictCheckResponse)
async def check_roster_conflicts(
    request: RosterConflictCheckRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Check for conflicts with existing roster entries before submission.

    This endpoint identifies existing roster assignments that would conflict
    with the new roster data being submitted. It helps prevent duplicate
    assignments and shows which entries would be overwritten.

    Returns detailed information about:
    - Conflicting employees and dates
    - Existing vs new shift assignments
    - Who submitted the existing entries and when
    - Summary statistics of conflicts
    """

    # Check user permissions (HR or Manager only)
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions.",
        )

    try:
        service = RosterService(db)
        conflict_result = await service.check_roster_conflicts(
            conflict_request=request, current_user_id=current_user.id
        )

        return conflict_result

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to check roster conflicts: {str(e)}",
        )


@router.post("/submit", response_model=RosterSubmissionResponse)
async def submit_roster(
    request: RosterMappingRequestEnhanced = None,
    roster_data: str = Form(None, description="JSON string containing roster data"),
    title: str = Form(None, description="Roster submission title"),
    description: str = Form(None, description="Roster submission description"),
    roster_start_date: str = Form(None, description="Roster period start date (YYYY-MM-DD)"),
    roster_end_date: str = Form(None, description="Roster period end date (YYYY-MM-DD)"),
    week_off_config: str = Form("[]", description="JSON array of week-off days"),
    file: UploadFile = File(None, description="Optional Excel roster file (.xlsx, .xls, .csv)"),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Submit validated roster data and create roster submission with entries.

    Supports both:
    1. JSON request (backward compatibility)
    2. Multipart form data with optional file upload

    This endpoint processes the validated roster data and creates permanent records.
    """

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions.",
        )

    try:
        # Handle both JSON requests and form data requests
        if request is not None:
            # JSON request (backward compatibility)
            enhanced_request = request
        else:
            # Form data request (with optional file upload)
            if not roster_data or not title or not roster_start_date or not roster_end_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Missing required form fields: roster_data, title, roster_start_date, roster_end_date",
                )

            # Parse form data
            try:
                parsed_roster_data = json.loads(roster_data)
                parsed_week_off_config = json.loads(week_off_config)
                start_date = datetime.strptime(roster_start_date, "%Y-%m-%d").date()
                end_date = datetime.strptime(roster_end_date, "%Y-%m-%d").date()
            except (json.JSONDecodeError, ValueError) as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid data format: {str(e)}"
                )

            # Handle file upload if provided
            file_path = None
            file_size = None
            original_filename = None

            if file and file.filename:
                # Validate file type
                allowed_extensions = (".xlsx", ".xls", ".csv")
                if not file.filename.lower().endswith(allowed_extensions):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invalid file type. Allowed types: {', '.join(allowed_extensions)}",
                    )

                # Create media directory if it doesn't exist
                settings = get_settings()
                media_dir = os.path.join(settings.media_root, "rosters")
                os.makedirs(media_dir, exist_ok=True)

                # Generate unique filename
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                file_extension = os.path.splitext(file.filename)[1]
                unique_filename = f"roster_{timestamp}_{current_user.employee_id}{file_extension}"
                file_path = os.path.join(media_dir, unique_filename)

                # Save the uploaded file
                file_content = await file.read()
                file_size = len(file_content)
                with open(file_path, "wb") as f:
                    f.write(file_content)

                original_filename = file.filename

            # Create enhanced request object
            enhanced_request = RosterMappingRequestEnhanced(
                roster_data=parsed_roster_data,
                title=title,
                description=description,
                roster_start_date=start_date,
                roster_end_date=end_date,
                week_off_config=parsed_week_off_config,
                original_filename=original_filename,
                file_path=file_path,
                file_size=file_size,
            )

        service = RosterService(db)
        submission = await service.process_roster_submission(enhanced_request, current_user.id, current_user)

        return RosterSubmissionResponse(
            id=str(submission.id),
            title=submission.title,
            description=submission.description,
            roster_start_date=submission.roster_start_date,
            roster_end_date=submission.roster_end_date,
            status=submission.status,
            original_filename=submission.original_filename,
            file_path=submission.file_path,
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
            submitted_by_name=(
                submission.submitted_by.full_name if submission.submitted_by else None
            ),
            processed_by_id=(
                str(submission.processed_by_id) if submission.processed_by_id else None
            ),
            processed_by_name=(
                submission.processed_by.full_name if submission.processed_by else None
            ),
            validation_errors=submission.validation_errors,
            processing_logs=submission.processing_logs,
        )

    except HTTPException:
        raise
    except Exception as e:
        # Clean up the file if there was an error and file was uploaded
        if "file_path" in locals() and file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass  # Ignore cleanup errors
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit roster: {str(e)}",
        )


@router.post("/submit-with-file", response_model=RosterSubmissionResponse)
async def submit_roster_with_file(
    roster_data: str = Form(..., description="JSON string containing roster data"),
    title: str = Form(..., description="Roster submission title"),
    description: str = Form(None, description="Roster submission description"),
    roster_start_date: str = Form(..., description="Roster period start date (YYYY-MM-DD)"),
    roster_end_date: str = Form(..., description="Roster period end date (YYYY-MM-DD)"),
    week_off_config: str = Form("[]", description="JSON array of week-off days"),
    file: UploadFile = File(..., description="Original Excel roster file"),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Submit validated roster data with the original Excel file.
    This endpoint processes the validated roster data and saves the original Excel file.
    """
    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions.",
        )

    try:
        # Parse JSON data from form fields
        try:
            parsed_roster_data = json.loads(roster_data)
            parsed_week_off_config = json.loads(week_off_config)
            start_date = datetime.strptime(roster_start_date, "%Y-%m-%d").date()
            end_date = datetime.strptime(roster_end_date, "%Y-%m-%d").date()
        except (json.JSONDecodeError, ValueError) as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid data format: {str(e)}"
            )

        # Validate file type
        if not file.filename.endswith((".xlsx", ".xls")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only Excel files (.xlsx, .xls) are allowed",
            )

        # Create media directory if it doesn't exist
        settings = get_settings()
        media_dir = os.path.join(settings.media_root, "rosters")
        os.makedirs(media_dir, exist_ok=True)

        # Generate unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_extension = os.path.splitext(file.filename)[1]
        unique_filename = f"roster_{timestamp}_{current_user.employee_id}{file_extension}"
        file_path = os.path.join(media_dir, unique_filename)

        # Save the uploaded file
        file_content = await file.read()
        with open(file_path, "wb") as f:
            f.write(file_content)

        # Create enhanced request object with file information
        enhanced_request = RosterMappingRequestEnhanced(
            roster_data=parsed_roster_data,
            title=title,
            description=description,
            roster_start_date=start_date,
            roster_end_date=end_date,
            week_off_config=parsed_week_off_config,
            original_filename=file.filename,
            file_path=file_path,
            file_size=len(file_content),
        )

        # Process the submission
        service = RosterService(db)
        submission = await service.process_roster_submission(enhanced_request, current_user.id, current_user)

        return RosterSubmissionResponse(
            id=str(submission.id),
            title=submission.title,
            description=submission.description,
            roster_start_date=submission.roster_start_date,
            roster_end_date=submission.roster_end_date,
            status=submission.status,
            original_filename=submission.original_filename,
            file_path=submission.file_path,
            file_size=submission.file_size,
            total_rows=submission.total_rows,
            total_employees=submission.total_employees,
            successful_entries=0,  # Will be updated during processing
            failed_entries=0,  # Will be updated during processing
            processing_errors=[],  # Will be populated if there are errors
            submitted_by=current_user.employee_id,
            submitted_at=submission.created_at,
        )

    except HTTPException:
        raise
    except Exception as e:
        # Clean up the file if there was an error
        if "file_path" in locals() and os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit roster with file: {str(e)}",
        )


@router.post("/map-shifts")
async def map_roster_shifts(
    request: RosterMappingRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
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
            detail="Access denied. This feature requires HR or Manager permissions.",
        )

    try:
        # For backward compatibility, create a basic submission
        enhanced_request = RosterMappingRequestEnhanced(
            roster_data=request.roster_data,
            title=f"Roster Submission - {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            description=request.notes if hasattr(request, "notes") else None,
            roster_start_date=date.today(),
            roster_end_date=date.today() + timedelta(days=30),  # Default 30-day period
            week_off_config=[],
            effective_from=date.today(),
            notes=request.notes if hasattr(request, "notes") else None,
        )

        service = RosterService(db)
        submission = await service.process_roster_submission(enhanced_request, current_user.id, current_user)

        return {
            "success": True,
            "message": f"Successfully processed roster for {submission.total_employees} employees",
            "submission_id": str(submission.id),
            "status": submission.status.value,
            "successful_entries": submission.successful_entries,
            "failed_entries": submission.failed_entries,
            "mapped_at": submission.processed_at or submission.submitted_at,
            "mapped_by": current_user.employee_id,
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to map roster shifts: {str(e)}",
        )


@router.get("/validation-schema")
async def get_validation_schema(
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get current validation schema with valid values for dropdowns.
    """

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires HR or Manager permissions.",
        )

    # Get valid shift codes
    shift_result = await db.execute(
        select(Shift.code).where(and_(Shift.is_active == True, Shift.code.isnot(None)))
    )
    shift_codes = list(shift_result.scalars().all())

    # Get valid locations
    location_result = await db.execute(
        select(Location.location_code).where(Location.is_active == True)
    )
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
            "SL_NO",
            "CLIENT",
            "EMP_ID",
            "Location",
            "Department",
            "Role",
            "NAME",
        ],
        "updated_at": datetime.utcnow(),
    }


@router.get("/holidays")
async def get_holidays_for_roster(
    location_id: str | None = None,
    year: int | None = None,
    month: int | None = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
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
            detail="Access denied. This feature requires Manager or HR permissions.",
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

    # Location filtering - temporarily disabled due to model mismatch
    # The Holiday model uses 'state' field instead of 'location_id'
    # For now, show all active holidays
    conditions.append(Holiday.is_active == True)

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

        holiday_list.append(
            {
                "holiday_id": str(holiday.holiday_id),
                "name": holiday.name,
                "date": holiday.holiday_date.isoformat(),
                "formatted_date": holiday.holiday_date.strftime("%A, %B %d, %Y"),
                "type": holiday.type.value,
                "is_mandatory": holiday.type == HolidayType.ALL,
                "is_optional": holiday.type == HolidayType.OPTIONAL,
                "location_specific": len(holiday.state) > 0 and "All States" not in holiday.state,
                "days_from_today": days_diff,
                "days_text": days_text,
                "description": holiday.description,
                "is_recurring": holiday.is_recurring,
            }
        )

    # Group holidays by month for better organization
    monthly_holidays = {}
    for holiday in holiday_list:
        month_key = holiday["date"][:7]  # YYYY-MM
        month_name = date.fromisoformat(holiday["date"]).strftime("%B %Y")

        if month_key not in monthly_holidays:
            monthly_holidays[month_key] = {"month": month_name, "holidays": []}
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
            "location_context": (
                str(location_id) if location_id else str(current_user.work_location_id)
            ),
        },
        "filters_applied": {
            "year": year,
            "month": month,
            "location_id": (
                location_id or str(current_user.work_location_id)
                if current_user.work_location_id
                else None
            ),
        },
        "retrieved_at": datetime.utcnow(),
    }


# Roster Override Endpoints


@router.post("/validate-override", response_model=RosterOverrideValidationResponse)
async def validate_roster_override(
    request: RosterOverrideValidationRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Validate roster override data against existing roster entries.

    This endpoint:
    1. Validates the new roster data (basic validation like existing /validate)
    2. Compares against existing roster entries for the same date range
    3. Identifies added, modified, and removed employees
    4. Generates human-readable diff categorized by employee
    5. Returns validation results with change summary

    The response includes a validation token that must be used in subsequent
    override confirmation to ensure security and prevent stale submissions.
    """

    # Check user permissions (HR or Manager only)
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Roster override requires HR or Manager permissions.",
        )

    try:
        # Step 1: Basic roster validation
        validation_request = RosterValidationRequest(
            roster_data=request.roster_data,
            roster_start_date=request.roster_start_date,
            roster_end_date=request.roster_end_date,
        )

        # Reuse existing validation logic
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

        # Get all valid location codes
        location_result = await db.execute(
            select(Location.location_code).where(Location.is_active == True)
        )
        valid_location_codes = set(location_result.scalars().all())

        # Validate each row
        for row_index, row_data in enumerate(request.roster_data, 1):
            row_errors = []

            # Validate Employee ID
            employee_id = row_data.get("EMP_ID", "").strip()
            if not employee_id:
                row_errors.append("Employee ID is required")
            elif employee_id not in existing_employee_ids:
                row_errors.append(f"Employee ID '{employee_id}' not found in system")


            # Validate shift assignments
            for field_name, shift_value in row_data.items():
                if field_name.startswith("day_"):
                    if not shift_value or str(shift_value).strip() == "":
                        row_errors.append(f"Missing shift assignment in {field_name}")
                    else:
                        shift_code = str(shift_value).strip()
                        if shift_code not in valid_shift_codes:
                            row_errors.append(f"Invalid shift code '{shift_code}' in {field_name}")

            if row_errors:
                for error in row_errors:
                    validation_errors.append(
                        ValidationError(
                            row_number=row_index,
                            field=None,
                            error=error,
                            current_value=None,
                            suggested_value=None,
                        )
                    )
            else:
                valid_rows += 1

        # Create validation summary
        validation_summary = ValidationSummary(
            total_rows=total_rows,
            valid_rows=valid_rows,
            invalid_rows=total_rows - valid_rows,
            total_errors=len(validation_errors),
            is_valid=len(validation_errors) == 0,
        )

        # If basic validation failed, return early
        if not validation_summary.is_valid:
            return RosterOverrideValidationResponse(
                is_valid=False,
                has_changes=False,
                can_override=False,
                validation_summary=validation_summary,
                validation_errors=validation_errors,
                validation_recommendations=recommendations,
                roster_comparison={
                    "error": "Basic validation failed, roster comparison not performed"
                },
                total_employees_new=len(
                    set(row.get("EMP_ID", "") for row in request.roster_data if row.get("EMP_ID"))
                ),
                total_employees_existing=0,
                total_changes=0,
                employees_affected=0,
                validated_at=datetime.utcnow(),
                existing_submissions_found=[],
            )

        # Step 2: Compare with existing roster entries
        service = RosterService(db)
        comparison_result = await service.compare_roster_with_existing(
            new_roster_data=request.roster_data,
            start_date=request.roster_start_date,
            end_date=request.roster_end_date,
            location_filter=request.location_filter,
            current_user=current_user,
        )

        return RosterOverrideValidationResponse(
            is_valid=validation_summary.is_valid,
            has_changes=comparison_result["has_changes"],
            can_override=validation_summary.is_valid and comparison_result["can_override"],
            validation_summary=validation_summary,
            validation_errors=validation_errors,
            validation_recommendations=recommendations,
            roster_comparison=comparison_result["comparison_details"],
            added_employees=comparison_result["added_employees"],
            modified_employees=comparison_result["modified_employees"],
            removed_employees=comparison_result["removed_employees"],
            total_employees_new=comparison_result["total_employees_new"],
            total_employees_existing=comparison_result["total_employees_existing"],
            total_changes=comparison_result["total_changes"],
            employees_affected=comparison_result["employees_affected"],
            validated_at=datetime.utcnow(),
            existing_submissions_found=comparison_result["existing_submissions"],
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to validate roster override: {str(e)}",
        )


@router.post("/override-confirm", response_model=RosterOverrideConfirmResponse)
async def confirm_roster_override(
    request: RosterOverrideConfirmRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Confirm and apply roster override after validation.

    This endpoint:
    1. Validates the security token from the validation response
    2. Applies the roster override by creating new submission
    3. Marks existing conflicting entries as replaced/inactive
    4. Creates audit log entries for all changes
    5. Sends notifications to affected employees (if requested)
    6. Returns confirmation with processing results
    """

    # Check user permissions (HR or Manager only)
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Roster override requires HR or Manager permissions.",
        )

    try:
        # TODO: Validate security token (implement token validation)
        # For now, we'll proceed with processing

        service = RosterService(db)

        # Process the roster override
        override_result = await service.process_roster_override(
            roster_data=request.roster_data,
            title=request.title,
            description=request.description,
            start_date=request.roster_start_date,
            end_date=request.roster_end_date,
            week_off_config=request.week_off_config,
            override_reason=request.override_reason,
            notify_employees=request.notify_employees,
            effective_immediately=request.effective_immediately,
            submitted_by_id=current_user.id,
            current_user=current_user,
        )

        return RosterOverrideConfirmResponse(
            success=override_result["success"],
            submission_id=override_result["submission_id"],
            submission_title=override_result["submission_title"],
            total_entries_processed=override_result["total_entries_processed"],
            successful_entries=override_result["successful_entries"],
            failed_entries=override_result["failed_entries"],
            employees_affected=override_result["employees_affected"],
            existing_entries_replaced=override_result["existing_entries_replaced"],
            new_entries_created=override_result["new_entries_created"],
            processed_at=datetime.utcnow(),
            processed_by=current_user.employee_id,
            notifications_sent=override_result["notifications_sent"],
            processing_logs=override_result["processing_logs"],
            audit_log_id=override_result.get("audit_log_id"),
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to confirm roster override: {str(e)}",
        )


# Roster History and Management Endpoints


@router.get("/submissions", response_model=RosterSubmissionListResponse)
async def get_roster_submissions(
    status: RosterStatus | None = None,
    submitted_by_id: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    year: int | None = None,
    month: int | None = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get roster submission history with filtering.

    This endpoint allows managers and HR to view their roster submission history.
    """

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions.",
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
        limit=limit,
    )

    submissions, total = await service.get_roster_submissions(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin,
    )

    submission_responses = []
    for submission in submissions:
        submission_responses.append(
            RosterSubmissionResponse(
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
                submitted_by_name=(
                    submission.submitted_by.full_name if submission.submitted_by else None
                ),
                processed_by_id=(
                    str(submission.processed_by_id) if submission.processed_by_id else None
                ),
                processed_by_name=(
                    submission.processed_by.full_name if submission.processed_by else None
                ),
                validation_errors=submission.validation_errors,
                processing_logs=submission.processing_logs,
            )
        )

    return RosterSubmissionListResponse(
        submissions=submission_responses, total=total, skip=skip, limit=limit
    )


@router.get("/submissions/{submission_id}", response_model=RosterSubmissionResponse)
async def get_roster_submission(
    submission_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get specific roster submission details."""

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions.",
        )

    service = RosterService(db)
    submission = await service.get_roster_submission(UUID(submission_id))

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Roster submission not found"
        )

    # Access control: non-HR users can only see their own submissions
    if not (current_user.is_hr or current_user.is_admin):
        if submission.submitted_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own submissions.",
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
        submitted_by_name=(submission.submitted_by.full_name if submission.submitted_by else None),
        processed_by_id=(str(submission.processed_by_id) if submission.processed_by_id else None),
        processed_by_name=(submission.processed_by.full_name if submission.processed_by else None),
        validation_errors=submission.validation_errors,
        processing_logs=submission.processing_logs,
    )


@router.get("/entries", response_model=RosterEntryListResponse)
async def get_roster_entries(
    roster_submission_id: str | None = None,
    employee_id: str | None = None,
    roster_date: date | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    shift_id: str | None = None,
    location_id: str | None = None,
    is_current: bool | None = None,
    is_week_off: bool | None = None,
    is_holiday: bool | None = None,
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get roster entries with filtering."""

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        # Regular employees can only see their own entries
        if employee_id and UUID(employee_id) != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own roster entries.",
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
        limit=limit,
    )

    entries, total = await service.get_roster_entries(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin,
    )

    entry_responses = []
    for entry in entries:
        entry_responses.append(
            RosterEntryResponse(
                id=str(entry.id),
                roster_submission_id=str(entry.roster_submission_id),
                employee_id=(
                    entry.employee.employee_id if entry.employee else str(entry.employee_id)
                ),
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
                updated_at=entry.updated_at,
            )
        )

    return RosterEntryListResponse(entries=entry_responses, total=total, skip=skip, limit=limit)


@router.get("/statistics", response_model=dict)
async def get_roster_statistics(
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get roster statistics for dashboard."""

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions.",
        )

    service = RosterService(db)
    stats = await service.get_roster_statistics(
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin,
    )

    return stats


@router.get("/employee/{employee_id}/current-shift")
async def get_employee_current_shift(
    employee_id: str,
    target_date: date | None = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get employee's current shift assignment."""

    employee_uuid = UUID(employee_id)

    # Access control: employees can only see their own shifts
    # HR and managers can see any employee's shifts
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        if employee_uuid != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view your own shift assignments.",
            )

    service = RosterService(db)
    entry = await service.get_employee_current_shift(employee_uuid, target_date)

    if not entry:
        return {
            "employee_id": employee_id,
            "date": target_date or date.today(),
            "shift": None,
            "message": "No shift assignment found for this date",
        }

    return {
        "employee_id": employee_id,
        "date": entry.roster_date,
        "shift": {
            "id": str(entry.shift_id) if entry.shift_id else None,
            "code": entry.shift_code,
            "name": entry.shift.name if entry.shift else entry.shift_code,
            "start_time": (
                str(entry.shift.start_time) if entry.shift and entry.shift.start_time else None
            ),
            "end_time": str(entry.shift.end_time) if entry.shift and entry.shift.end_time else None,
            "is_week_off": entry.is_week_off,
            "is_holiday": entry.is_holiday,
        },
        "is_week_off": entry.is_week_off,
        "is_holiday": entry.is_holiday,
        "shift_code": entry.shift_code,
        "location": {
            "id": str(entry.location_id) if entry.location_id else None,
            "name": entry.location.name if entry.location else None,
        },
        "submission": {
            "id": str(entry.roster_submission_id),
            "title": entry.roster_submission.title if entry.roster_submission else None,
        },
        "effective_period": {"from": entry.effective_from, "to": entry.effective_to},
    }


@router.get("/submissions/{submission_id}/entries", response_model=RosterEntryListResponse)
async def get_roster_submission_entries(
    submission_id: str,
    skip: int = 0,
    limit: int = 1000,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get all roster entries for a specific submission.

    This endpoint returns the detailed rows/entries that were submitted
    for a particular roster submission, allowing users to see exactly
    what data was processed.
    """

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions.",
        )

    # First verify the submission exists and user has access
    service = RosterService(db)
    submission = await service.get_roster_submission(UUID(submission_id))

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Roster submission not found"
        )

    # Access control: non-HR users can only see their own submissions
    if not (current_user.is_hr or current_user.is_admin):
        if submission.submitted_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only view entries for your own submissions.",
            )

    # Get entries for this submission
    query_params = RosterEntryListQuery(
        roster_submission_id=submission_id,
        skip=skip,
        limit=limit,
    )

    entries, total = await service.get_roster_entries(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=current_user.is_hr or current_user.is_admin,
    )

    entry_responses = []
    for entry in entries:
        entry_responses.append(
            RosterEntryResponse(
                id=str(entry.id),
                roster_submission_id=str(entry.roster_submission_id),
                employee_id=(
                    entry.employee.employee_id if entry.employee else str(entry.employee_id)
                ),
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
                updated_at=entry.updated_at,
            )
        )

    return RosterEntryListResponse(entries=entry_responses, total=total, skip=skip, limit=limit)


@router.put("/submissions/{submission_id}/entries", response_model=RosterUpdateResponse)
async def update_roster_submission_entries(
    submission_id: str,
    request: RosterUpdateRequest,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Update roster entries for a specific submission.

    This endpoint allows users to modify roster data for specific dates
    within an existing submission. Each change is tracked and validated.
    """

    # Check user permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This feature requires Manager or HR permissions.",
        )

    # Verify the submission exists and user has access
    service = RosterService(db)
    submission = await service.get_roster_submission(UUID(submission_id))

    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Roster submission not found"
        )

    # Access control: non-HR users can only edit their own submissions
    if not (current_user.is_hr or current_user.is_admin):
        if submission.submitted_by_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. You can only edit your own submissions.",
            )

    try:
        # Process the roster updates
        results = await service.update_roster_entries(
            submission_id=UUID(submission_id), update_request=request, updated_by_id=current_user.id, current_user=current_user
        )

        return results

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update roster entries: {str(e)}",
        )


@router.get("/employee/shift-schedule")
async def get_employee_shift_schedule(
    month: int | None = None,
    year: int | None = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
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
        limit=1000,  # Large limit to get all entries in the range
    )

    entries, total = await service.get_roster_entries(
        query_params,
        current_user_id=current_user.id,
        is_hr_or_admin=False,  # Employee view
    )

    # Create a map of date to roster entry for easy lookup
    # Handle duplicates: prioritize manual overrides first, then most recent entries
    roster_map = {}
    for entry in entries:
        existing_entry = roster_map.get(entry.roster_date)
        if not existing_entry:
            # No existing entry for this date, add it
            roster_map[entry.roster_date] = entry
        else:
            # There's already an entry for this date, decide which one to keep
            if entry.is_manual_override and not existing_entry.is_manual_override:
                # New entry is manual override, existing is not - prefer manual override
                roster_map[entry.roster_date] = entry
            elif not entry.is_manual_override and existing_entry.is_manual_override:
                # Existing is manual override, new is not - keep existing
                continue
            elif entry.created_at > existing_entry.created_at:
                # Both same type, prefer more recent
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
                "has_roster_entry": True,
            }

            # Get shift timings if available
            if entry.shift:
                start_time = (
                    entry.shift.start_time.strftime("%I:%M %p") if entry.shift.start_time else None
                )
                end_time = (
                    entry.shift.end_time.strftime("%I:%M %p") if entry.shift.end_time else None
                )
                if start_time and end_time:
                    schedule_day["shift_timings"] = f"{start_time} – {end_time}"

        else:
            # No roster entry - week-off should only come from roster mappings, not weekends
            schedule_day = {
                "date": current_date.isoformat(),
                "day_name": current_date.strftime("%a"),
                "day_number": current_date.day,
                "month_name": current_date.strftime("%B"),
                "is_working_day": False,  # No roster entry means no work scheduled
                "shift_code": None,
                "shift_name": "No Schedule",
                "shift_timings": None,
                "is_week_off": False,  # Week-off only comes from actual roster entries
                "is_holiday": False,
                "location": None,
                "has_roster_entry": False,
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
            "description": f"21st {start_date.strftime('%B %Y')} to 20th {end_date.strftime('%B %Y')}",
        },
        "schedule": schedule,
        "summary": {
            "total_days": len(schedule),
            "working_days": len([d for d in schedule if d["is_working_day"]]),
            "week_offs": len([d for d in schedule if d["is_week_off"]]),
            "holidays": len([d for d in schedule if d["is_holiday"]]),
            "scheduled_days": len([d for d in schedule if d["has_roster_entry"]]),
            "unscheduled_days": len([d for d in schedule if not d["has_roster_entry"]]),
        },
        "retrieved_at": datetime.utcnow(),
    }


@router.get("/shift-history", response_model=ShiftHistoryResponse)
@handle_service_errors("get_shift_history")
async def get_shift_history(
    employee_id: str = Query(..., description="Employee ID to get shift history for"),
    target_date: date = Query(..., description="Date to get shift history for (YYYY-MM-DD)"),
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get shift history for a specific employee on a specific date.

    Shows the complete timeline of changes for a shift assignment:
    - When it was first assigned
    - Any subsequent changes through re-uploads
    - Manual overrides
    - Who made each change and when
    """
    # Look up employee by employee_id (like "IEIPL2416") or UUID
    try:
        # First try to treat it as UUID
        employee_uuid = UUID(employee_id)
        employee_result = await db.execute(
            select(Employee).where(Employee.id == employee_uuid)
        )
    except ValueError:
        # If not UUID, look up by employee_id string
        employee_result = await db.execute(
            select(Employee).where(Employee.employee_id == employee_id)
        )

    target_employee = employee_result.scalar_one_or_none()
    if not target_employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with ID '{employee_id}' not found"
        )

    employee_uuid = target_employee.id

    # Check access permissions
    # HR/Admin can view anyone's history
    # Employees can only view their own history
    # Managers can view their direct reports' history
    if not (current_user.is_admin or current_user.is_hr or current_user.is_system_user):
        if employee_uuid != current_user.id:
            # Check if current user is the manager
            if target_employee.manager_l1_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only view shift history for yourself or your direct reports"
                )

    # Get shift history
    roster_service = RosterService(db)
    history_data = await roster_service.get_shift_history(employee_uuid, target_date)

    return ShiftHistoryResponse(**history_data)
