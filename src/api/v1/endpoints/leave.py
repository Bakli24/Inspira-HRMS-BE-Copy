from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import (
    get_current_hr_user,
    get_current_manager_user,
    get_current_user,
)
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.location import Location
from src.models.leave import Holiday, HolidayType, LeaveStatus
from src.schemas.leave_schemas import (  # Holiday schemas; Leave balance schemas
    HolidayCreate,
    HolidayBulkCreate,
    HolidayListResponse,
    HolidayResponse,
    HolidayUpdate,
    YearlyHolidaySummary,
    LeaveApplicationApproval,
    LeaveApplicationCreate,
    LeaveApplicationListResponse,
    LeaveApplicationResponse,
    LeaveBalanceResponse,
)
from src.services.leave_service import LeaveService
from src.utils.response_handler import APIResponse, handle_db_transaction

router = APIRouter(prefix="/leave", tags=["leave"])


async def resolve_employee_id(employee_id: str, db: AsyncSession) -> UUID:
    """
    Resolve employee_id parameter to UUID.
    Accepts either UUID format or employee_id string format.
    """
    try:
        # Try to parse as UUID first
        return UUID(employee_id)
    except ValueError:
        # If not a valid UUID, treat as employee_id string and look up the UUID
        result = await db.execute(select(Employee.id).where(Employee.employee_id == employee_id))
        employee_uuid = result.scalar_one_or_none()

        if not employee_uuid:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail=f"Employee with ID '{employee_id}' not found.",
            )

        return employee_uuid


# Holiday Management Endpoints
def _format_holiday_response(h: Holiday) -> HolidayResponse:
    """Helper to format a Holiday model to HolidayResponse with robust type mapping"""
    h_type_obj = h.type
    type_str = ""
    
    # Standardize type string from Enum or DB value
    if hasattr(h_type_obj, "name"):
        type_str = h_type_obj.name.upper()
    elif hasattr(h_type_obj, "value"):
        type_str = str(h_type_obj.value).upper()
    else:
        type_str = str(h_type_obj).split('.')[-1].upper()

    # Derived flags - treat everything except OPTIONAL as mandatory by default
    is_mandatory = type_str != "OPTIONAL"
    is_optional = type_str == "OPTIONAL"
    is_company_wide = not h.state or len(h.state) == 0
    
    # Frontend normalization: Map mandatory variations to 'ALL' for UI badges
    display_type = "ALL" if is_mandatory else "OPTIONAL"

    return HolidayResponse(
        holiday_id=str(h.holiday_id),
        name=h.name,
        description=h.description,
        holiday_date=h.holiday_date,
        type=display_type,
        state=h.state,
        is_active=h.is_active,
        is_recurring=h.is_recurring,
        created_at=h.created_at,
        updated_at=h.updated_at,
        created_by_id=str(h.created_by_id) if h.created_by_id else None,
        updated_by_id=str(h.updated_by_id) if h.updated_by_id else None,
        state_names=h.state,
        created_by_name=h.created_by.full_name if h.created_by else None,
        is_mandatory=is_mandatory,
        is_optional=is_optional,
        is_company_wide=is_company_wide,
        holiday_type=type_str
    )


@router.post("/holidays")
@handle_db_transaction(commit_transaction=True, success_message="Holiday created successfully")
async def create_holiday(
    holiday_data: HolidayCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user),
):
    """Create a new holiday (HR only)"""
    service = LeaveService(db)
    holiday = await service.create_holiday(holiday_data, current_user.id)

    return _format_holiday_response(holiday)


@router.get("/holidays", response_model=HolidayListResponse)
async def get_holidays(
    year: int | None = Query(None, ge=2020, le=2050),
    month: int | None = Query(None, ge=1, le=12),
    type: HolidayType | None = Query(None),
    state: str | None = Query(None),
    location_id: UUID | None = Query(None),
    is_active: bool | None = Query(None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get holidays with filtering"""
    service = LeaveService(db)

    # Default year to 2026 if not provided
    year = year or 2026
    
    # Auto-filter by state for regular employees (non-HR/Manager/Admin)
    query_state = state
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        # We need to get the state from the user's location
        # Since work_location might not be eager-loaded, we look it up if needed
        loc_id = current_user.work_location_id or current_user.base_location_id
        if loc_id:
            loc_res = await db.execute(select(Location.state).where(Location.id == loc_id))
            query_state = loc_res.scalar_one_or_none()
        
        # Override the state filter for regular employees to show only theirs + national
        state = query_state

    holidays, total = await service.get_holidays(
        year=year,
        month=month,
        holiday_type=type,
        location_id=location_id,
        state=state,
        is_active=is_active,
        skip=skip,
        limit=limit,
    )

    holiday_responses = [_format_holiday_response(h) for h in holidays]

    # Calculate monthly grouped data and summary if requested
    monthly_grouped = None
    summary = None

    if year:
        monthly_grouped = {}
        mandatory_count = 0
        optional_count = 0
        company_wide_count = 0

        for idx, h in enumerate(holidays):
            resp = holiday_responses[idx]
            
            # Grouping
            month_name = h.holiday_date.strftime("%B")
            if month_name not in monthly_grouped:
                monthly_grouped[month_name] = []
            monthly_grouped[month_name].append(resp)

            # Counting
            if resp.is_mandatory:
                if resp.is_company_wide:
                    company_wide_count += 1
                else:
                    mandatory_count += 1
            elif resp.type == "OPTIONAL":
                optional_count += 1

        summary = YearlyHolidaySummary(
            total=len(holiday_responses),
            mandatory=mandatory_count + company_wide_count,
            optional=optional_count,
            year=year,
            month=month,
            location_context=str(location_id or current_user.work_location_id or current_user.base_location_id)
        )
 
    return HolidayListResponse(
        holidays=holiday_responses,
        total=total,
        skip=skip,
        limit=limit,
        monthly_grouped=monthly_grouped,
        summary=summary
    )


@router.get("/holidays/upcoming", response_model=list[HolidayResponse])
async def get_upcoming_holidays(
    days_ahead: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get upcoming holidays"""
    service = LeaveService(db)
    holidays = await service.get_upcoming_holidays(
        location_id=None, days_ahead=days_ahead
    )

    return [_format_holiday_response(h) for h in holidays]


@router.get("/holidays/{holiday_id}", response_model=HolidayResponse)
async def get_holiday(
    holiday_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get holiday by ID"""
    service = LeaveService(db)
    try:
        holiday_uuid = UUID(holiday_id)
    except ValueError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid holiday_id format. Must be a valid UUID.",
        )
    h = await service.get_holiday(holiday_uuid)
    if not h:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Holiday not found")

    return _format_holiday_response(h)


@router.put("/holidays/{holiday_id}", response_model=HolidayResponse)
async def update_holiday(
    holiday_id: str,
    holiday_data: HolidayUpdate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user),
):
    """Update holiday (HR only)"""
    service = LeaveService(db)

    try:
        holiday_uuid = UUID(holiday_id)
    except ValueError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid holiday_id format. Must be a valid UUID.",
        )

    holiday = await service.update_holiday(holiday_uuid, holiday_data, current_user.id)

    if not holiday:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Holiday not found")

    return HolidayResponse(
        holiday_id=str(holiday.holiday_id),
        name=holiday.name,
        description=holiday.description,
        holiday_date=holiday.holiday_date,
        type=holiday.type,
        state=holiday.state,
        is_active=holiday.is_active,
        is_recurring=holiday.is_recurring,
        created_at=holiday.created_at,
        updated_at=holiday.updated_at,
        created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
        updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
        state_names=holiday.state,
        created_by_name=holiday.created_by.full_name if holiday.created_by else None,
    )


@router.delete("/holidays/{holiday_id}")
async def delete_holiday(
    holiday_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user),
):
    """Delete holiday (HR only)"""
    service = LeaveService(db)

    try:
        holiday_uuid = UUID(holiday_id)
    except ValueError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid holiday_id format. Must be a valid UUID.",
        )

    deleted = await service.delete_holiday(holiday_uuid)

    if not deleted:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Holiday not found")

    return {"message": "Holiday deleted successfully"}


@router.post("/holidays/bulk-upload")
@handle_db_transaction(commit_transaction=True, success_message="Holidays uploaded successfully")
async def bulk_upload_holidays(
    holiday_data: HolidayBulkCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user),
):
    """Bulk create holidays (HR only)"""
    service = LeaveService(db)
    holidays = await service.bulk_create_holidays(holiday_data, current_user.id)

    return [
        HolidayResponse(
            holiday_id=str(holiday.holiday_id),
            name=holiday.name,
            description=holiday.description,
            holiday_date=holiday.holiday_date,
            type=holiday.type,
            state=holiday.state,
            is_active=holiday.is_active,
            is_recurring=holiday.is_recurring,
            created_at=holiday.created_at,
            updated_at=holiday.updated_at,
            created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
            updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
            state_names=holiday.state,
            created_by_name=(current_user.full_name if holiday.created_by_id == current_user.id else None),
        )
        for holiday in holidays
    ]


# Leave Application Endpoints
@router.post("/applications", response_model=LeaveApplicationResponse)
async def create_leave_application(
    application_data: LeaveApplicationCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Create leave application"""
    # Check if employee has sufficient leave balance
    service = LeaveService(db)
    balances = await service.get_employee_leave_balances(
        current_user.id, application_data.start_date.year
    )

    # Find balance for requested leave type
    leave_balance = None
    for balance in balances:
        if balance.leave_type == application_data.leave_type:
            leave_balance = balance
            break

    if leave_balance:
        # Calculate working days for validation
        working_days = await service._calculate_working_days(
            application_data.start_date, application_data.end_date, current_user.id
        )

        if application_data.is_half_day:
            working_days = 0.5

        if working_days > leave_balance.available:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient leave balance. Available: {leave_balance.available}, Requested: {working_days}",
            )

    application = await service.create_leave_application(current_user.id, application_data)

    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type_id=str(application.leave_type_id),
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=(str(application.reviewed_by_id) if application.reviewed_by_id else None),
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=(
            str(application.hr_approved_by_id) if application.hr_approved_by_id else None
        ),
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=(application.reviewed_by.full_name if application.reviewed_by else None),
        hr_approver_name=(
            application.hr_approved_by.full_name if application.hr_approved_by else None
        ),
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.get("/applications", response_model=LeaveApplicationListResponse)
async def get_leave_applications(
    employee_id: str | None = Query(None),
    leave_type_id: str | None = Query(None),
    status: LeaveStatus | None = Query(None),
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    year: int | None = Query(None, ge=2020, le=2050),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get leave applications with filtering"""
    service = LeaveService(db)

    # Access control: employees can only see their own applications
    # HR and managers can see all applications
    query_employee_id = None
    if employee_id:
        employee_uuid = await resolve_employee_id(employee_id, db)

        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            if employee_uuid != current_user.id:
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="Access denied. You can only view your own applications.",
                )
        query_employee_id = employee_uuid
    else:
        # If no employee_id specified and user is not HR/manager, show only their applications
        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            query_employee_id = current_user.id

    applications, total = await service.get_leave_applications(
        employee_id=query_employee_id,
        leave_type=leave_type_id,  # Fixed: parameter name should match service method signature
        status=status,
        start_date=start_date,
        end_date=end_date,
        year=year,
        skip=skip,
        limit=limit,
    )

    application_responses = [
        LeaveApplicationResponse(
            id=str(app.id),
            employee_id=str(app.employee_id),
            leave_type_id=str(app.leave_type_id),
            start_date=app.start_date,
            end_date=app.end_date,
            total_days=app.total_days,
            working_days=app.working_days,
            reason=app.reason,
            emergency_contact=app.emergency_contact,
            is_half_day=app.is_half_day,
            status=app.status,
            applied_on=app.applied_on,
            reviewed_by_id=str(app.reviewed_by_id) if app.reviewed_by_id else None,
            reviewed_on=app.reviewed_on,
            reviewer_comments=app.reviewer_comments,
            hr_approved_by_id=(str(app.hr_approved_by_id) if app.hr_approved_by_id else None),
            hr_approved_on=app.hr_approved_on,
            hr_comments=app.hr_comments,
            duration_text=app.duration_text,
            is_pending=app.is_pending,
            is_approved=app.is_approved,
            employee_name=app.employee.full_name if app.employee else None,
            reviewer_name=app.reviewed_by.full_name if app.reviewed_by else None,
            hr_approver_name=(app.hr_approved_by.full_name if app.hr_approved_by else None),
            created_at=app.created_at,
            updated_at=app.updated_at,
        )
        for app in applications
    ]

    return LeaveApplicationListResponse(
        applications=application_responses, total=total, skip=skip, limit=limit
    )


@router.get("/applications/{application_id}", response_model=LeaveApplicationResponse)
async def get_leave_application(
    application_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get leave application by ID"""
    service = LeaveService(db)

    try:
        application_uuid = UUID(application_id)
    except ValueError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid application_id format. Must be a valid UUID.",
        )

    application = await service.get_leave_application(application_uuid)

    if not application:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND, detail="Leave application not found"
        )

    # Access control
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        if application.employee_id != current_user.id:
            raise HTTPException(status_code=http_status.HTTP_403_FORBIDDEN, detail="Access denied")

    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type_id=str(application.leave_type_id),
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=(str(application.reviewed_by_id) if application.reviewed_by_id else None),
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=(
            str(application.hr_approved_by_id) if application.hr_approved_by_id else None
        ),
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=(application.reviewed_by.full_name if application.reviewed_by else None),
        hr_approver_name=(
            application.hr_approved_by.full_name if application.hr_approved_by else None
        ),
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.put("/applications/{application_id}/approve", response_model=LeaveApplicationResponse)
async def approve_leave_application(
    application_id: str,
    approval_data: LeaveApplicationApproval,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_manager_user),
):
    """Approve or reject leave application (Manager/HR only)"""
    service = LeaveService(db)

    try:
        application_uuid = UUID(application_id)
    except ValueError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid application_id format. Must be a valid UUID.",
        )

    # Determine if this is HR approval
    is_hr_approval = current_user.is_hr or current_user.is_admin

    application = await service.approve_leave_application(
        application_uuid, approval_data, current_user.id, is_hr_approval
    )

    if not application:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND, detail="Leave application not found"
        )

    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type_id=str(application.leave_type_id),
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=(str(application.reviewed_by_id) if application.reviewed_by_id else None),
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=(
            str(application.hr_approved_by_id) if application.hr_approved_by_id else None
        ),
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=(application.reviewed_by.full_name if application.reviewed_by else None),
        hr_approver_name=(
            application.hr_approved_by.full_name if application.hr_approved_by else None
        ),
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


@router.put("/applications/{application_id}/cancel", response_model=LeaveApplicationResponse)
async def cancel_leave_application(
    application_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Cancel leave application (Employee action)"""
    service = LeaveService(db)

    try:
        application_uuid = UUID(application_id)
    except ValueError:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Invalid application_id format. Must be a valid UUID.",
        )

    application = await service.cancel_leave_application(application_uuid, current_user.id)

    if not application:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail="Leave application not found or cannot be cancelled",
        )

    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type_id=str(application.leave_type_id),
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=(str(application.reviewed_by_id) if application.reviewed_by_id else None),
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=(
            str(application.hr_approved_by_id) if application.hr_approved_by_id else None
        ),
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=(application.reviewed_by.full_name if application.reviewed_by else None),
        hr_approver_name=(
            application.hr_approved_by.full_name if application.hr_approved_by else None
        ),
        created_at=application.created_at,
        updated_at=application.updated_at,
    )


# Leave Balance Endpoints
@router.get("/balances", response_model=list[LeaveBalanceResponse])
async def get_leave_balances(
    employee_id: str | None = Query(None),
    year: int | None = Query(None, ge=2020, le=2050),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get leave balances"""
    service = LeaveService(db)

    # Access control
    query_employee_id = current_user.id
    if employee_id:
        employee_uuid = await resolve_employee_id(employee_id, db)

        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            if employee_uuid != current_user.id:
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN,
                    detail="Access denied. You can only view your own leave balances.",
                )
        query_employee_id = employee_uuid

    balances = await service.get_employee_leave_balances(query_employee_id, year)

    return [
        LeaveBalanceResponse(
            id=str(balance.id),
            employee_id=str(balance.employee_id),
            leave_type_id=str(balance.leave_type_id),
            year=balance.year,
            total_entitled=balance.total_entitled,
            used=balance.used,
            available=balance.available,
            carried_forward=balance.carried_forward,
            remaining=balance.available,
            is_active=balance.is_active,
            created_at=balance.created_at,
            updated_at=balance.updated_at,
        )
        for balance in balances
    ]


# Statistics Endpoints
@router.get("/statistics", response_model=dict)
async def get_leave_statistics(
    year: int | None = Query(None, ge=2020, le=2050),
    employee_id: str | None = Query(None),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get leave statistics"""
    service = LeaveService(db)

    # Access control for employee-specific stats
    query_employee_id = None
    if employee_id:
        employee_uuid = await resolve_employee_id(employee_id, db)

        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            if employee_uuid != current_user.id:
                raise HTTPException(
                    status_code=http_status.HTTP_403_FORBIDDEN, detail="Access denied"
                )
        query_employee_id = employee_uuid
    elif not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        # Non-privileged users can only see their own stats
        query_employee_id = current_user.id

    stats = await service.get_leave_statistics(year, query_employee_id)
    return stats
