"""
Shift Management Endpoints for HR and Manager access with audit trails.

This module provides endpoints for HR and Managers to view and edit employee shift schedules
with proper role-based access control and comprehensive audit logging.
"""

from datetime import date, datetime, time, timedelta
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.dependencies.auth import get_current_user
from src.core.enums import AuditActionEnum, ModuleEnum
from src.models.delegation import Delegation
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.notification import (
    Notification,
    NotificationCategory,
    NotificationPriority,
    NotificationType,
)
from src.models.rbac import AuditLog
from src.models.roster import RosterEntry, RosterStatus, RosterSubmission
from src.models.shift import EmployeeShiftMapping, Shift
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter()


# Pydantic schemas
class ShiftInfo(BaseModel):
    """Shift information schema"""

    id: str
    name: str
    code: str | None = None
    start_time: str
    end_time: str | None = None
    duration_hours: float
    is_overnight: bool = False
    shift_type: str | None = None
    color_code: str | None = None
    description: str | None = None


class CreateShiftRequest(BaseModel):
    """Request to create a new shift"""

    name: str = Field(..., min_length=1, max_length=100, description="Shift name")
    code: str | None = Field(None, min_length=1, max_length=20, description="Short code like 'M', 'E', 'N', 'G'")
    description: str | None = Field(None, max_length=500, description="Shift description")
    start_time: str = Field(..., description="Start time in HH:MM format (24-hour)")
    duration_hours: float = Field(..., gt=0, le=24, description="Duration in hours (e.g., 8.0, 9.5, 12.0)")
    end_time: str | None = Field(None, description="End time in HH:MM format (optional, will be calculated if not provided)")
    shift_type: str | None = Field(None, max_length=50, description="Shift type: REGULAR, NIGHT, WEEKEND, FLEXIBLE")
    color_code: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$", description="Hex color code for UI")
    break_duration_minutes: int | None = Field(0, ge=0, le=480, description="Total break time in minutes")
    meal_break_duration_minutes: int | None = Field(0, ge=0, le=120, description="Meal break time in minutes")
    is_active: bool = Field(True, description="Whether the shift is active")
    is_default: bool = Field(False, description="Whether this is the default shift for new employees")


class CreateShiftResponse(BaseModel):
    """Response for shift creation"""

    success: bool
    message: str
    shift: ShiftInfo


class EmployeeShiftScheduleDay(BaseModel):
    """Single day shift schedule"""

    date: date
    day_name: str  # Mon, Tue, Wed, etc.
    day_number: int  # 1, 2, 3, etc.
    month_name: str  # January, February, etc.
    shift_id: str | None = None
    shift_code: str | None = None
    shift_name: str | None = None
    shift_timings: str | None = None
    is_week_off: bool = False
    is_holiday: bool = False
    is_working_day: bool = True
    can_edit: bool = False  # Whether this date can be edited (today or future)
    assigned_by: str | None = None
    assigned_at: datetime | None = None
    notes: str | None = None


class EmployeeShiftSchedule(BaseModel):
    """Employee shift schedule response"""

    employee_id: str
    employee_name: str
    month: int
    year: int
    month_name: str
    schedule: List[EmployeeShiftScheduleDay]
    total_working_days: int
    total_week_offs: int
    total_holidays: int
    period: dict | None = None  # Period information like "21 Jul 2025 - 20 Aug 2025"


class ShiftAssignmentRequest(BaseModel):
    """Request to assign shift to employee for specific dates"""

    employee_id: str = Field(..., description="Employee UUID")
    shift_id: str = Field(..., description="Shift UUID")
    start_date: date = Field(..., description="Start date for assignment")
    end_date: date | None = Field(None, description="End date (if null, single day)")
    notes: str | None = Field(None, description="Notes for assignment")
    override_existing: bool = Field(False, description="Override existing assignments")


class ShiftAssignmentResponse(BaseModel):
    """Response for shift assignment"""

    success: bool
    message: str
    assigned_dates: List[date]
    skipped_dates: List[date] = []
    conflicts: List[dict] = []


class EmployeeBasicInfo(BaseModel):
    """Basic employee information for shift management"""

    id: str
    employee_id: str
    full_name: str
    department: str | None = None
    current_shift: ShiftInfo | None = None
    manager_l1_name: str | None = None


async def get_or_create_manual_roster_submission(
    db: AsyncSession, submitted_by_id: UUID, assignment_date: date
) -> RosterSubmission:
    """
    Get or create a special roster submission for manual shift assignments.
    This ensures that manual assignments have a valid roster_submission_id.
    """

    # Use a consistent title pattern for manual submissions
    title = f"Manual Shift Assignment - {assignment_date.strftime('%B %Y')}"

    # Try to find existing manual submission for this month
    start_of_month = assignment_date.replace(day=1)
    if assignment_date.month == 12:
        end_of_month = assignment_date.replace(
            year=assignment_date.year + 1, month=1, day=1
        ) - timedelta(days=1)
    else:
        end_of_month = assignment_date.replace(month=assignment_date.month + 1, day=1) - timedelta(
            days=1
        )

    existing_result = await db.execute(
        select(RosterSubmission).where(
            and_(
                RosterSubmission.title == title,
                RosterSubmission.submitted_by_id == submitted_by_id,
                RosterSubmission.roster_start_date == start_of_month,
                RosterSubmission.roster_end_date == end_of_month,
            )
        )
    )

    existing_submission = existing_result.scalar_one_or_none()
    if existing_submission:
        return existing_submission

    # Create new manual submission for this month
    manual_submission = RosterSubmission(
        title=title,
        description=f"Automatically created submission for manual shift assignments in {assignment_date.strftime('%B %Y')}",
        roster_start_date=start_of_month,
        roster_end_date=end_of_month,
        status=RosterStatus.COMPLETED,  # Manual assignments are always completed
        submitted_by_id=submitted_by_id,
        processed_by_id=submitted_by_id,
        processed_at=datetime.utcnow(),
        total_rows=0,  # Will be updated as assignments are added
        successful_entries=0,  # Will be updated as assignments are added
        failed_entries=0,
    )

    db.add(manual_submission)
    await db.flush()  # Get the ID

    return manual_submission


async def check_shift_management_permission(
    current_user: Employee, target_employee_id: UUID | None = None, db: AsyncSession = None
) -> bool:
    """
    Check if user has permission to manage shifts.

    Rules:
    - HR: Can manage shifts for all employees
    - Manager: Can manage shifts for direct reports only
    - Admin: Can manage shifts for all employees
    - Employee: Cannot manage shifts (view only for self)
    """
    # Admin and HR have full access
    if current_user.is_admin or current_user.is_hr:
        return True

    # Manager can manage direct reports or delegated reports
    if target_employee_id and db:
        # Check if direct manager
        if current_user.is_manager:
            result = await db.execute(
                select(Employee.id).where(
                    and_(Employee.id == target_employee_id, Employee.manager_l1_id == current_user.id)
                )
            )
            if result.scalar_one_or_none():
                return True

        # Check for delegation
        current_time = datetime.utcnow()
        delegator_ids_query = (
            select(Delegation.delegator_id)
            .where(
                and_(
                    Delegation.delegate_id == current_user.id,
                    Delegation.module == ModuleEnum.SHIFT,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
        )
        
        delegated_result = await db.execute(
            select(Employee.id).where(
                and_(
                    Employee.id == target_employee_id,
                    Employee.manager_l1_id.in_(delegator_ids_query)
                )
            )
        )
        return delegated_result.scalar_one_or_none() is not None

    return False


async def log_shift_change(
    db: AsyncSession,
    employee_id: UUID,
    action: str,
    old_shift: dict | None,
    new_shift: dict | None,
    changed_by_id: UUID,
    dates: List[date],
    notes: str | None = None,
):
    """Create audit log entry for shift changes"""

    details = {
        "action": action,
        "affected_dates": [d.isoformat() for d in dates],
        "old_shift": old_shift,
        "new_shift": new_shift,
        "notes": notes,
    }

    audit_log = AuditLog(
        employee_id=employee_id,
        action=AuditActionEnum.UPDATE.value,
        resource_type="shift_assignment",
        resource_id=str(employee_id),
        details=f"Shift {action.lower()} by {changed_by_id} for dates: {', '.join([d.isoformat() for d in dates])}. {notes or ''}",
        metadata=details,
    )

    db.add(audit_log)


@router.get("/employees")
@handle_service_errors("Get employees for shift management")
async def get_employees_for_shift_management(
    request: Request,
    search: str | None = Query(None, description="Search by name or employee ID"),
    department_id: str | None = Query(None, description="Filter by department"),
    manager_id: str | None = Query(None, description="Filter by manager (for HR use)"),
    limit: int = Query(50, le=200, description="Limit results"),
    offset: int = Query(0, description="Offset for pagination"),
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get employees that current user can manage shifts for.

    - HR/Admin: See all employees
    - Manager: See only direct reports
    """

    # Build base query
    query = (
        select(Employee)
        .options(selectinload(Employee.department), selectinload(Employee.manager_l1))
        .where(Employee.is_active == True)
    )

    # Apply role-based filtering
    if current_user.is_hr or current_user.is_admin:
        # HR and Admin can see all employees
        pass
    elif current_user.is_manager or True: # Check for delegation even if not a manager
        # Managers can see their reports, Delegates can see their delegators' reports
        current_time = datetime.utcnow()
        delegator_ids_query = (
            select(Delegation.delegator_id)
            .where(
                and_(
                    Delegation.delegate_id == current_user.id,
                    Delegation.module == ModuleEnum.SHIFT,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
        )
        
        query = query.where(
            or_(
                Employee.manager_l1_id == current_user.id,
                Employee.manager_l1_id.in_(delegator_ids_query)
            )
        )
        
        # Check if they have ANY access (either manager or delegate)
        # If they don't have manager role AND no delegations, they'll get an empty list
        # We could still keep the 403 but the 'or True' with the filter is safer if we want to allow 
        # people who are ONLY delegates but not managers in their own right.

    # Apply filters
    if search:
        search_term = f"%{search}%"
        query = query.where(
            or_(
                Employee.employee_id.ilike(search_term),
                Employee.first_name.ilike(search_term),
                Employee.last_name.ilike(search_term),
                Employee.email.ilike(search_term),
                func.concat(Employee.first_name, " ", Employee.last_name).ilike(search_term),
            )
        )

    if department_id:
        query = query.where(Employee.department_id == UUID(department_id))

    if manager_id and (current_user.is_hr or current_user.is_admin):
        query = query.where(Employee.manager_l1_id == UUID(manager_id))

    # Apply pagination
    query = query.offset(offset).limit(limit)

    result = await db.execute(query)
    employees = result.scalars().all()

    # Get current shift for each employee
    employee_info = []
    for emp in employees:
        # Get current active shift mapping
        shift_query = (
            select(EmployeeShiftMapping, Shift)
            .join(Shift, EmployeeShiftMapping.shift_id == Shift.id)
            .where(
                and_(
                    EmployeeShiftMapping.employee_id == emp.id,
                    EmployeeShiftMapping.is_active == True,
                    EmployeeShiftMapping.effective_from <= datetime.utcnow(),
                    or_(
                        EmployeeShiftMapping.effective_to.is_(None),
                        EmployeeShiftMapping.effective_to > datetime.utcnow(),
                    ),
                )
            )
            .order_by(EmployeeShiftMapping.effective_from.desc())
            .limit(1)
        )

        shift_result = await db.execute(shift_query)
        shift_mapping = shift_result.first()

        current_shift = None
        if shift_mapping:
            mapping, shift = shift_mapping
            current_shift = ShiftInfo(
                id=str(shift.id),
                name=shift.name,
                code=shift.code,
                start_time=shift.start_time.strftime("%H:%M"),
                end_time=shift.calculated_end_time.strftime("%H:%M"),
                duration_hours=shift.duration_hours,
                is_overnight=shift.is_overnight,
                shift_type=shift.shift_type,
                color_code=shift.color_code,
                description=shift.description,
            )

        employee_info.append(
            EmployeeBasicInfo(
                id=str(emp.id),
                employee_id=emp.employee_id,
                full_name=emp.full_name,
                department=emp.department.name if emp.department else None,
                current_shift=current_shift,
                manager_l1_name=emp.manager_l1.full_name if emp.manager_l1 else None,
            )
        )

    return employee_info


@router.get("/shifts", response_model=List[ShiftInfo])
async def get_available_shifts(
    request: Request,
    active_only: bool = Query(True, description="Only return active shifts"),
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get all available shifts for assignment"""

    # Check permissions
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    query = select(Shift)

    if active_only:
        query = query.where(Shift.is_active == True)

    query = query.order_by(Shift.name)

    result = await db.execute(query)
    shifts = result.scalars().all()

    return [
        ShiftInfo(
            id=str(shift.id),
            name=shift.name,
            code=shift.code,
            start_time=shift.start_time.strftime("%H:%M"),
            end_time=shift.calculated_end_time.strftime("%H:%M"),
            duration_hours=shift.duration_hours,
            is_overnight=shift.is_overnight,
            shift_type=shift.shift_type,
            color_code=shift.color_code,
            description=shift.description,
        )
        for shift in shifts
    ]


@router.get("/employee/{employee_id}/schedule", response_model=EmployeeShiftSchedule)
async def get_employee_shift_schedule_for_management(
    request: Request,
    employee_id: str,
    month: int = Query(..., ge=1, le=12, description="Month (1-12)"),
    year: int = Query(..., ge=2020, le=2030, description="Year"),
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get employee's shift schedule for management view with edit permissions.
    Shows schedule from 21st of previous month to 20th of specified month.
    """

    employee_uuid = UUID(employee_id)

    # Check permissions
    can_manage = await check_shift_management_permission(current_user, employee_uuid, db)
    if not can_manage:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to manage this employee's shifts",
        )

    # Get employee details
    emp_result = await db.execute(select(Employee).where(Employee.id == employee_uuid))
    employee = emp_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    # Calculate date range (21st of previous month to 20th of target month)
    if month == 1:
        prev_month, prev_year = 12, year - 1
    else:
        prev_month, prev_year = month - 1, year

    start_date = date(prev_year, prev_month, 21)

    # End date is 20th of target month
    end_date = date(year, month, 20)

    # Get roster entries with precedence logic applied
    roster_result = await db.execute(
        select(RosterEntry, Shift)
        .outerjoin(Shift, RosterEntry.shift_id == Shift.id)
        .where(
            and_(
                RosterEntry.employee_id == employee_uuid,
                RosterEntry.roster_date >= start_date,
                RosterEntry.roster_date <= end_date,
                RosterEntry.is_processed == True,
            )
        )
        .order_by(RosterEntry.roster_date)
    )

    all_roster_entries = roster_result.all()

    # Group entries by date and apply precedence logic
    entries_by_date = {}
    for entry, shift in all_roster_entries:
        roster_date = entry.roster_date
        if roster_date not in entries_by_date:
            entries_by_date[roster_date] = []
        entries_by_date[roster_date].append((entry, shift))

    # Create lookup dict using precedence logic
    roster_dict = {}
    for roster_date, date_entries in entries_by_date.items():
        # Apply precedence: manual override first, then latest created_at
        date_entries.sort(
            key=lambda x: (x[0].is_manual_override, x[0].created_at),
            reverse=True
        )
        # Use the highest priority entry
        roster_dict[roster_date] = date_entries[0]

    # Generate schedule for each day
    schedule = []
    current_date = start_date
    today = date.today()

    while current_date <= end_date:
        can_edit = current_date >= today  # Can only edit today and future dates

        if current_date in roster_dict:
            entry, shift = roster_dict[current_date]

            shift_timings = None
            if shift:
                shift_timings = f"{shift.start_time.strftime('%I:%M %p')} – {shift.calculated_end_time.strftime('%I:%M %p')}"

            schedule_day = EmployeeShiftScheduleDay(
                date=current_date,
                day_name=current_date.strftime("%a"),  # Mon, Tue, Wed, etc.
                day_number=current_date.day,  # 1, 2, 3, etc.
                month_name=current_date.strftime("%B"),  # January, February, etc.
                shift_id=str(entry.shift_id) if entry.shift_id else None,
                shift_code=entry.shift_code,
                shift_name=shift.name if shift else entry.shift_code,
                shift_timings=shift_timings,
                is_week_off=entry.is_week_off,
                is_holiday=entry.is_holiday,
                is_working_day=not (entry.is_week_off or entry.is_holiday),
                can_edit=can_edit,
                assigned_by=None,  # RosterEntry doesn't have assigned_by field
                assigned_at=entry.created_at,
                notes=None,  # RosterEntry doesn't have notes field
            )
        else:
            # No roster entry - week-off should only come from roster mappings, not weekends
            schedule_day = EmployeeShiftScheduleDay(
                date=current_date,
                day_name=current_date.strftime("%a"),  # Mon, Tue, Wed, etc.
                day_number=current_date.day,  # 1, 2, 3, etc.
                month_name=current_date.strftime("%B"),  # January, February, etc.
                shift_code=None,
                shift_name="No Schedule",
                is_week_off=False,  # Week-off only comes from actual roster entries
                is_working_day=False,  # No roster entry means no work scheduled
                can_edit=can_edit,
            )

        schedule.append(schedule_day)
        current_date += timedelta(days=1)

    # Calculate statistics
    total_working_days = sum(1 for day in schedule if day.is_working_day)
    total_week_offs = sum(1 for day in schedule if day.is_week_off)
    total_holidays = sum(1 for day in schedule if day.is_holiday)

    # Create period description (same as roster endpoint)
    period_info = {
        "description": f"{start_date.strftime('%d %b %Y')} - {end_date.strftime('%d %b %Y')}",
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }

    return EmployeeShiftSchedule(
        employee_id=employee_id,
        employee_name=employee.full_name,
        month=month,
        year=year,
        month_name=date(year, month, 1).strftime("%B"),
        schedule=schedule,
        total_working_days=total_working_days,
        total_week_offs=total_week_offs,
        total_holidays=total_holidays,
        period=period_info,
    )


@router.post("/assign-shift", response_model=ShiftAssignmentResponse)
async def assign_employee_shift(
    fastapi_request: Request,
    request: ShiftAssignmentRequest,
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Assign shift to employee for specified date range.
    Only allows assignments for today and future dates.
    Creates audit trail for all changes.
    """

    employee_uuid = UUID(request.employee_id)
    shift_uuid = UUID(request.shift_id)

    # Check permissions
    can_manage = await check_shift_management_permission(current_user, employee_uuid, db)
    if not can_manage:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to manage this employee's shifts",
        )

    # Validate employee exists
    emp_result = await db.execute(select(Employee).where(Employee.id == employee_uuid))
    employee = emp_result.scalar_one_or_none()
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

    # Validate shift exists
    shift_result = await db.execute(
        select(Shift).where(and_(Shift.id == shift_uuid, Shift.is_active == True))
    )
    shift = shift_result.scalar_one_or_none()
    if not shift:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Shift not found or inactive"
        )

    # Validate dates
    today = date.today()
    if request.start_date < today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot assign shifts for past dates"
        )

    end_date = request.end_date or request.start_date
    if end_date < request.start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="End date cannot be before start date"
        )

    # Generate list of dates to assign
    dates_to_assign = []
    current_date = request.start_date
    while current_date <= end_date:
        dates_to_assign.append(current_date)
        current_date += timedelta(days=1)

    # Check for existing assignments
    existing_result = await db.execute(
        select(RosterEntry, Shift)
        .outerjoin(Shift, RosterEntry.shift_id == Shift.id)
        .where(
            and_(
                RosterEntry.employee_id == employee_uuid,
                RosterEntry.roster_date.in_(dates_to_assign),
            )
        )
    )

    existing_entries = {entry.roster_date: (entry, shift) for entry, shift in existing_result.all()}

    # Process assignments
    assigned_dates = []
    skipped_dates = []
    conflicts = []

    for assign_date in dates_to_assign:
        if assign_date in existing_entries:
            existing_entry, existing_shift = existing_entries[assign_date]

            if not request.override_existing:
                skipped_dates.append(assign_date)
                conflicts.append(
                    {
                        "date": assign_date.isoformat(),
                        "existing_shift": (
                            existing_shift.name if existing_shift else existing_entry.shift_code
                        ),
                        "message": f"Date {assign_date} already has shift assignment",
                    }
                )
                continue

            # Update existing entry
            old_shift_info = {
                "id": str(existing_entry.shift_id) if existing_entry.shift_id else None,
                "code": existing_entry.shift_code,
                "name": existing_shift.name if existing_shift else existing_entry.shift_code,
            }

            existing_entry.shift_id = shift_uuid
            existing_entry.shift_code = shift.code or shift.name
            existing_entry.assigned_by_id = current_user.id
            existing_entry.is_manual_override = True
            existing_entry.notes = request.notes
            existing_entry.updated_at = datetime.utcnow()

            # Log the change
            new_shift_info = {"id": str(shift.id), "code": shift.code, "name": shift.name}

            await log_shift_change(
                db,
                employee_uuid,
                "UPDATED",
                old_shift_info,
                new_shift_info,
                current_user.id,
                [assign_date],
                request.notes,
            )

        else:
            # Create new entry - need to get or create a manual assignment roster submission
            manual_submission = await get_or_create_manual_roster_submission(
                db, current_user.id, assign_date
            )

            new_entry = RosterEntry(
                roster_submission_id=manual_submission.id,
                employee_id=employee_uuid,
                roster_date=assign_date,
                shift_id=shift_uuid,
                shift_code=shift.code or shift.name,
                effective_from=assign_date,  # Required field
                is_manual_override=True,
                is_processed=True,  # Mark as processed since it's manual assignment
                is_week_off=False,  # Default for regular shift assignments
                is_holiday=False,  # Default for regular shift assignments
            )

            db.add(new_entry)

            # Log the assignment
            new_shift_info = {"id": str(shift.id), "code": shift.code, "name": shift.name}

            await log_shift_change(
                db,
                employee_uuid,
                "ASSIGNED",
                None,
                new_shift_info,
                current_user.id,
                [assign_date],
                request.notes,
            )

        assigned_dates.append(assign_date)

    # Commit all changes
    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to assign shifts: {str(e)}",
        )

    # Send notification to employee about shift change
    if assigned_dates:
        try:
            # Create notification message
            date_range = ""
            if len(assigned_dates) == 1:
                date_range = assigned_dates[0].strftime("%d %b %Y")
            else:
                date_range = f"{assigned_dates[0].strftime('%d %b %Y')} - {assigned_dates[-1].strftime('%d %b %Y')}"

            title = "Shift Assignment Updated"
            message = f"Your shift has been updated to '{shift.name}' for {date_range} by {current_user.full_name}."

            if request.notes:
                message += f" Note: {request.notes}"

            # Create notification directly using AsyncSession
            notification = Notification(
                recipient_id=employee_uuid,
                notification_type=NotificationType.READ,
                category=NotificationCategory.SHIFT_MANAGEMENT,
                title=title,
                message=message,
                priority=NotificationPriority.NORMAL,
                sender_id=current_user.id,
                notification_metadata={
                    "shift_id": str(shift.id),
                    "shift_name": shift.name,
                    "assigned_dates": [d.isoformat() for d in assigned_dates],
                    "assigned_by": current_user.full_name,
                    "notes": request.notes,
                },
                tags=["shift_change", "schedule_update"],
            )

            db.add(notification)
            await db.commit()

        except Exception as e:
            # Log error but don't fail the main operation
            print(f"Failed to send shift change notification: {e}")

    return ShiftAssignmentResponse(
        success=True,
        message=f"Successfully assigned {shift.name} to {employee.full_name} for {len(assigned_dates)} days",
        assigned_dates=assigned_dates,
        skipped_dates=skipped_dates,
        conflicts=conflicts,
    )


@router.get("/employee/{employee_id}/audit-trail")
async def get_shift_audit_trail(
    request: Request,
    employee_id: str,
    start_date: date | None = Query(None, description="Filter from date"),
    end_date: date | None = Query(None, description="Filter to date"),
    limit: int = Query(50, le=200, description="Limit results"),
    offset: int = Query(0, description="Offset for pagination"),
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get audit trail of shift changes for an employee.
    Shows who made changes, when, and what was changed.
    """

    employee_uuid = UUID(employee_id)

    # Check permissions - employee can see own audit trail, HR/managers can see their reports
    if str(employee_uuid) != str(current_user.id):
        can_manage = await check_shift_management_permission(current_user, employee_uuid, db)
        if not can_manage:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to view this employee's shift audit trail",
            )

    # Build query
    query = (
        select(AuditLog, Employee)
        .join(Employee, AuditLog.employee_id == Employee.id, isouter=True)
        .where(
            and_(
                AuditLog.employee_id == employee_uuid, AuditLog.resource_type == "shift_assignment"
            )
        )
    )

    # Apply date filters if provided
    if start_date:
        query = query.where(AuditLog.created_at >= start_date)
    if end_date:
        query = query.where(AuditLog.created_at <= end_date)

    # Order and paginate
    query = query.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    audit_entries = result.all()

    # Format response
    trail = []
    for audit_log, changed_by_emp in audit_entries:
        trail.append(
            {
                "id": str(audit_log.id),
                "timestamp": audit_log.created_at,
                "action": audit_log.action,
                "details": audit_log.details,
                "metadata": audit_log.metadata,
                "changed_by": {
                    "id": str(changed_by_emp.id) if changed_by_emp else None,
                    "name": changed_by_emp.full_name if changed_by_emp else "System",
                    "employee_id": changed_by_emp.employee_id if changed_by_emp else None,
                },
            }
        )

    return {"employee_id": employee_id, "audit_trail": trail, "total_entries": len(trail)}


@router.post("/shifts", response_model=CreateShiftResponse)
@handle_service_errors("Create new shift")
async def create_shift(
    request: Request,
    shift_data: CreateShiftRequest,
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Create a new shift in the database.

    Only HR and Admin users can create shifts.
    Validates shift timing and checks for conflicts.
    """

    # Check permissions - only HR and Admin can create shifts
    if not (current_user.is_hr or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR and Admin users can create shifts"
        )

    # Validate and parse start_time
    try:
        start_time_obj = datetime.strptime(shift_data.start_time, "%H:%M").time()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid start_time format. Use HH:MM (24-hour format)"
        )

    # Validate and parse end_time if provided
    end_time_obj = None
    if shift_data.end_time:
        try:
            end_time_obj = datetime.strptime(shift_data.end_time, "%H:%M").time()
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid end_time format. Use HH:MM (24-hour format)"
            )

    # Check if shift code already exists (if provided)
    if shift_data.code:
        existing_code_result = await db.execute(
            select(Shift).where(Shift.code == shift_data.code)
        )
        if existing_code_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Shift code '{shift_data.code}' already exists"
            )

    # Check if shift name already exists
    existing_name_result = await db.execute(
        select(Shift).where(Shift.name == shift_data.name)
    )
    if existing_name_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Shift name '{shift_data.name}' already exists"
        )

    # Calculate if shift is overnight
    is_overnight = False
    if end_time_obj:
        # If end time is provided, check if it's before start time (overnight)
        is_overnight = end_time_obj < start_time_obj
    else:
        # Calculate based on duration
        start_dt = datetime.combine(datetime.today(), start_time_obj)
        end_dt = start_dt + timedelta(hours=shift_data.duration_hours)
        is_overnight = end_dt.date() > start_dt.date()

    # If this is set as default, remove default from other shifts
    if shift_data.is_default:
        from sqlalchemy import update
        await db.execute(
            update(Shift).where(Shift.is_default == True).values(is_default=False)
        )

    try:
        # Create new shift
        new_shift = Shift(
            name=shift_data.name,
            code=shift_data.code,
            description=shift_data.description,
            start_time=start_time_obj,
            duration_hours=shift_data.duration_hours,
            end_time=end_time_obj,
            is_overnight=is_overnight,
            is_active=shift_data.is_active,
            is_default=shift_data.is_default,
            break_duration_minutes=shift_data.break_duration_minutes or 0,
            meal_break_duration_minutes=shift_data.meal_break_duration_minutes or 0,
            shift_type=shift_data.shift_type,
            color_code=shift_data.color_code or "#3498db",
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )

        db.add(new_shift)
        await db.flush()  # Get the ID

        # Create audit log
        audit_log = AuditLog(
            employee_id=current_user.id,
            action=AuditActionEnum.CREATE.value,
            resource_type="shift",
            resource_id=str(new_shift.id),
            details=f"Created new shift '{new_shift.name}' with code '{new_shift.code}' by {current_user.full_name}",
            metadata={
                "shift_name": new_shift.name,
                "shift_code": new_shift.code,
                "start_time": new_shift.start_time.strftime("%H:%M"),
                "duration_hours": new_shift.duration_hours,
                "shift_type": new_shift.shift_type,
                "is_overnight": new_shift.is_overnight,
                "created_by": current_user.full_name,
            },
        )
        db.add(audit_log)

        await db.commit()

        # Return response
        shift_info = ShiftInfo(
            id=str(new_shift.id),
            name=new_shift.name,
            code=new_shift.code,
            start_time=new_shift.start_time.strftime("%H:%M"),
            end_time=new_shift.calculated_end_time.strftime("%H:%M"),
            duration_hours=new_shift.duration_hours,
            is_overnight=new_shift.is_overnight,
            shift_type=new_shift.shift_type,
            color_code=new_shift.color_code,
            description=new_shift.description,
        )

        return CreateShiftResponse(
            success=True,
            message=f"Successfully created shift '{new_shift.name}'",
            shift=shift_info
        )

    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create shift: {str(e)}"
        )
