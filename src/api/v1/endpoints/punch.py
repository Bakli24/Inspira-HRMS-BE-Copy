"""Punch in/out endpoints with geo-tagging and geo-fencing"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.dependencies.auth import get_current_user, get_current_hr_manager_user
from src.core.config import get_settings
from src.core.enums import AuditActionEnum, ModuleEnum
from src.core.timezone_service import TimezoneService
from src.db.database import get_async_read_session, get_async_session
from src.models.employee import Employee
from src.models.leave import Holiday, HolidayType, LeaveApplication, LeaveStatus, LeaveType
from src.models.location import Location
from src.models.notification import NotificationCategory, NotificationPriority, NotificationType
from src.models.punch import PunchRecord
from src.models.roster import RosterEntry
from src.models.shift import EmployeeShiftMapping, Shift
from src.schemas.punch_schemas import (
    AttendanceHistoryQuery,
    AttendanceHistoryResponse,
    AttendanceRecordResponse,
    EmployeeAttendanceStatusResponse,
    HrPunchOverrideRequest,
    HrPunchOverrideResponse,
    HrPunchOverrideApprovalResponse,
    PunchInRequest,
    PunchOutRequest,
    PunchRecordResponse,
    PunchStatusResponse,
    PunchValidationResponse,
    ShiftInfoResponse,
    UpdatePunchTimesRequest,
    UpdatePunchTimesResponse,
)
from src.services.audit_service import AuditService
from src.services.hr_punch_override_service import HrPunchOverrideService
from src.services.notification_service import NotificationService
from src.services.shift_date_service import ShiftDateService
from src.services.shift_validation_service import ShiftValidationResult, ShiftValidationService
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/punch", tags=["Punch Management"])

# Rate limiter for punch operations
limiter = Limiter(key_func=get_remote_address)


async def build_shift_info(
    employee_id: UUID, target_date: date, session: AsyncSession
) -> ShiftInfoResponse | None:
    """Build comprehensive shift information from roster and shift data"""

    try:
        # Check for holiday first - Holiday takes precedence over rostered shifts
        is_h, h_name, holiday_obj = await is_week_off_or_holiday(employee_id, target_date, session)
        if is_h and h_name and h_name.startswith("Holiday"):
            # Determine the holiday type (GH or PH) if possible, default to GH
            actual_name = h_name.replace("Holiday: ", "") if "Holiday: " in h_name else h_name
            
            # Use the holiday object returned by is_week_off_or_holiday (already state-aware)
            h_type_code = "GH"
            if holiday_obj:
                if hasattr(holiday_obj.type, "name"):
                    h_type_code = holiday_obj.type.name
                else:
                    h_type_code = str(holiday_obj.type).split('.')[-1]

            return ShiftInfoResponse(
                shift_id=None,
                shift_name=actual_name,
                shift_code=h_type_code,
                start_time="00:00",
                end_time="23:59",
                duration_hours=0.0,
                total_work_hours=0.0,
                is_overnight=False,
                shift_type=h_type_code,
                color_code="#e74c3c" if h_type_code == "PH" else "#f39c12", 
                assigned_from_roster=True,
                roster_date=target_date,
                is_week_off=False,
                is_holiday=True,
                holiday_name=actual_name,
                roster_location=None,
            )

        # First, get roster entry for the specific date
        roster_result = await session.execute(
            select(RosterEntry, Shift, Location)
            .join(Shift, RosterEntry.shift_id == Shift.id, isouter=True)
            .join(Location, RosterEntry.location_id == Location.id, isouter=True)
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == target_date,
                    RosterEntry.is_processed,
                )
            )
            .order_by(desc(RosterEntry.created_at))
        )

        roster_data = roster_result.first()
    except Exception as e:
        # print(f"Error fetching roster data: {e}")
        return None

    if roster_data:
        # Use roster data first (most specific)
        roster_entry, shift, location = roster_data

        # If we have a shift, use it fully
        if shift:
            return ShiftInfoResponse(
                shift_id=shift.id,
                shift_name=shift.name,
                shift_code=roster_entry.shift_code or shift.code,
                start_time=shift.start_time.strftime("%H:%M"),
                end_time=shift.end_time.strftime("%H:%M") if shift.end_time else None,
                duration_hours=shift.duration_hours,
                total_work_hours=shift.total_work_hours,
                is_overnight=shift.is_overnight,
                shift_type=shift.shift_type,
                color_code=shift.color_code,
                assigned_from_roster=True,
                roster_date=roster_entry.roster_date,
                is_week_off=roster_entry.is_week_off,
                roster_location=location.name if location else None,
            )

        # If we only have roster entry with shift_code but no linked shift
        elif roster_entry.shift_code:
            # Create basic shift info from shift_code
            shift_name = f"{roster_entry.shift_code} Shift"
            default_times = {
                "Morning": ("09:00", "17:00"),
                "Afternoon": ("13:00", "21:00"),
                "Evening": ("17:00", "01:00"),
                "Night": ("21:00", "05:00"),
                "General": ("09:00", "17:00"),
            }

            start_time, end_time = default_times.get(roster_entry.shift_code, ("09:00", "17:00"))

            return ShiftInfoResponse(
                shift_id=None,
                shift_name=shift_name,
                shift_code=roster_entry.shift_code,
                start_time=start_time,
                end_time=end_time,
                duration_hours=8.0,  # Default 8 hours
                total_work_hours=8.0,
                is_overnight=roster_entry.shift_code in ["Night", "Evening"],
                shift_type="REGULAR",
                color_code="#3498db",  # Default blue
                assigned_from_roster=True,
                roster_date=roster_entry.roster_date,
                is_week_off=roster_entry.is_week_off,
                roster_location=location.name if location else None,
            )

    # No roster data = No schedule assigned
    return None


async def get_employee_work_location(employee_id: UUID, session: AsyncSession) -> Location | None:
    """Get employee's work location for geo-fencing"""

    query = (
        select(Location)
        .join(Employee, Employee.base_location_id == Location.id)
        .where(Employee.id == employee_id)
    )

    result = await session.execute(query)
    return result.scalar_one_or_none()


async def is_week_off_or_holiday(
    employee_id: UUID, target_date: date, session: AsyncSession
) -> tuple[bool, str | None, Holiday | None]:
    """Check if a date is a week off or holiday for the employee"""

    # Check if it's marked as week off in roster
    roster_query = select(RosterEntry).where(
        and_(
            RosterEntry.employee_id == employee_id,
            RosterEntry.roster_date == target_date,
            RosterEntry.is_processed == True,
            RosterEntry.is_week_off == True,
        )
    )

    roster_result = await session.execute(roster_query)
    week_off_entry = roster_result.first()

    if week_off_entry:
        return True, "Week Off", None

    # Check if it's a holiday
    employee_result = await session.execute(
        select(Employee)
        .where(Employee.id == employee_id)
    )
    employee = employee_result.scalar_one_or_none()

    if employee:
        # Prioritize work_location_id for state detection
        loc_id = employee.work_location_id or employee.base_location_id
        employee_state = None
        if loc_id:
            loc_res = await session.execute(select(Location.state).where(Location.id == loc_id))
            employee_state = loc_res.scalar_one_or_none()

        # Check for holidays: company-wide (empty state array) or state-specific
        if employee_state:
            # Check for holidays that apply to this state or are company-wide
            holiday_query = select(Holiday).where(
                and_(
                    Holiday.holiday_date == target_date,
                    Holiday.is_active == True,
                    or_(
                        # Company-wide holiday (empty state array)
                        func.cardinality(Holiday.state) == 0,
                        # State-specific holiday
                        Holiday.state.any(employee_state),
                        # All States tag in array
                        Holiday.state.any("All States")
                    )
                )
            )
        else:
            # If no employee state, only check for company-wide holidays
            holiday_query = select(Holiday).where(
                and_(
                    Holiday.holiday_date == target_date,
                    Holiday.is_active == True,
                    or_(
                        func.cardinality(Holiday.state) == 0,
                        Holiday.state.any("All States")
                    )
                )
            )

        holiday_result = await session.execute(holiday_query)
        holiday = holiday_result.first()

        if holiday:
            return True, f"Holiday: {holiday[0].name}" if holiday else "Holiday", holiday[0] if holiday else None

    return False, None, None


async def calculate_comp_off_credits(work_hours: float) -> float:
    """Calculate comp off credits based on work duration"""
    if work_hours >= 8.0:
        return 1.0
    elif work_hours >= 4.0:
        return 0.5
    else:
        return 0.0


async def create_comp_off_leave(
    employee_id: UUID,
    credits: float,
    punch_date: date,
    reason: str,
    session: AsyncSession,
) -> LeaveApplication:
    """Create a comp off leave application with the earned credits"""

    # Create a comp off leave application
    comp_off_leave = LeaveApplication(
        employee_id=employee_id,
        leave_type=LeaveType.COMP_OFF,
        start_date=punch_date,  # Using punch date as reference
        end_date=punch_date,
        days_requested=credits,
        reason=f"Comp off earned for working on {reason} - {punch_date}",
        status=LeaveStatus.APPROVED,  # Auto-approve comp off credits
        applied_on=datetime.now(timezone.utc),
        created_by_id=employee_id,
    )

    session.add(comp_off_leave)
    return comp_off_leave


async def get_punch_record_for_shift_date(
    employee_id: UUID, shift_date: date, session: AsyncSession
) -> PunchRecord | None:
    """Get punch record for the employee's shift date (handles rollover logic)"""

    query = (
        select(PunchRecord)
        .options(selectinload(PunchRecord.regularization_request))
        .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == shift_date))
        .order_by(desc(PunchRecord.created_at))
        .limit(1)
    )

    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_punch_record_for_calendar_date(
    employee_id: UUID, calendar_date: date, session: AsyncSession
) -> PunchRecord | None:
    """Get punch record for the employee's calendar date (actual punch date)"""

    query = (
        select(PunchRecord)
        .options(selectinload(PunchRecord.regularization_request))
        .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == calendar_date))
        .order_by(desc(PunchRecord.created_at))
        .limit(1)
    )

    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_most_recent_incomplete_punch(
    employee_id: UUID, session: AsyncSession, shift_date: date = None
) -> PunchRecord | None:
    """Get the most recent punch record that has punch_in but no punch_out for the given shift date"""

    conditions = [
        PunchRecord.employee_id == employee_id,
        PunchRecord.punch_in.isnot(None),
        PunchRecord.punch_out.is_(None)
    ]

    # If shift_date is provided, filter by that date
    if shift_date:
        conditions.append(PunchRecord.date == shift_date)

    query = (
        select(PunchRecord)
        .options(selectinload(PunchRecord.regularization_request))
        .where(and_(*conditions))
        .order_by(desc(PunchRecord.punch_in))
        .limit(1)
    )

    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_today_punch_record(
    employee_id: UUID, target_date: date, session: AsyncSession
) -> PunchRecord | None:
    """
    DEPRECATED: Use get_punch_record_for_shift_date instead.
    This function is kept for backward compatibility but may return incorrect results for night shifts.
    """
    return await get_punch_record_for_shift_date(employee_id, target_date, session)


def validate_punch_location(
    punch_lat: float,
    punch_long: float,
    office_lat: float,
    office_long: float,
    allowed_radius: float = 100.0,
) -> tuple[bool, float]:
    """Validate punch location against office location using Haversine formula"""

    import math

    # Convert to radians
    lat1, lon1, lat2, lon2 = map(math.radians, [punch_lat, punch_long, office_lat, office_long])

    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    distance = 6371000 * c  # Earth radius in meters

    is_valid = distance <= allowed_radius
    return is_valid, distance


def calculate_attendance_status(
    punch_record: PunchRecord,
    roster_shift_code: str | None = None,
    has_approved_leave: bool = False,
) -> str:
    """
    Calculate attendance status based on punch data, roster shift, and leave status.

    Priority order (UPDATED to handle leave on WO and CLIENT_HOLIDAY):
    1. CLIENT_HOLIDAY: Regularized as client holiday (always PRESENT, even with 0 hours)
    2. PUBLIC_HOLIDAY/GENERAL_HOLIDAY/WEEK_OFF: Special roster shifts take precedence over leave
    3. LEAVE: User has approved leave (only on regular working days)
    4. PUNCHED_IN: Only punch in, no punch out
    5. PRESENT: Complete punch in/out with >= 7 hours
    6. HALF_DAY: Complete punch in/out with 4-6.99 hours
    7. ABSENT: Complete punch in/out with < 4 hours (on regular working days) OR no punch in

    Args:
        punch_record: PunchRecord object
        roster_shift_code: Shift code from roster (PH, GH, WO, etc.)
        has_approved_leave: Whether employee has approved leave for this date
    """
    # Priority 0: CLIENT_HOLIDAY regularization - Always PRESENT regardless of hours
    # Reverting to broader check: holiday OR identical in/out times (00:00 to 00:00)
    is_holiday_override = punch_record.is_holiday or (punch_record.punch_in and punch_record.punch_in == punch_record.punch_out)
    
    if is_holiday_override and punch_record.punch_status == "REGULARIZED":
        if roster_shift_code in ["PH", "GH"]:
            return "PW"
        elif roster_shift_code == "NH":
            return "NW"
        elif roster_shift_code == "WO":
            return "WF"
        return "PRESENT"

    if hasattr(punch_record, 'regularization_request') and punch_record.regularization_request:
        from src.models.regularization import RegularizationReason, RegularizationStatus
        reg_request = punch_record.regularization_request
        # Check if it's an approved CLIENT_HOLIDAY regularization
        if (reg_request.reason_code == RegularizationReason.CLIENT_HOLIDAY and
            reg_request.status == RegularizationStatus.APPROVED):
            return "PRESENT"

    # Priority 1: Special shift codes (PH, GH, WO) - TAKE PRECEDENCE OVER LEAVE
    # Rationale: Can't take leave on non-working days (WO/PH/GH)
    has_complete_punch = punch_record.punch_in and punch_record.punch_out

    if roster_shift_code:
        # PUBLIC_HOLIDAY: PH shift without complete punch
        if roster_shift_code == "PH" and not has_complete_punch:
            return "PUBLIC_HOLIDAY"

        # GENERAL_HOLIDAY: GH shift without complete punch
        if roster_shift_code == "GH" and not has_complete_punch:
            return "GENERAL_HOLIDAY"

        # WEEK_OFF: WO shift without complete punch cycle (even if leave exists)
        if roster_shift_code == "WO" and not has_complete_punch:
            return "WEEK_OFF"

    # Priority 2: LEAVE - User has approved leave (only applies to regular working days)
    if has_approved_leave:
        return "LEAVE"

    # No punch in = ABSENT
    if not punch_record.punch_in:
        return "ABSENT"

    # Only punch in, no punch out = PUNCHED_IN
    if punch_record.punch_in and not punch_record.punch_out:
        return "PUNCHED_IN"

    # Complete punch cycle - check hours worked
    if has_complete_punch and punch_record.total_hours is not None:
        total_hours = float(punch_record.total_hours)

        # Check for non-working day work (PW, NW, WF)
        if total_hours >= 4.0:
            if roster_shift_code in ["PH", "GH"]:
                return "PW"
            elif roster_shift_code == "NH":
                return "NW"
            elif roster_shift_code == "WO":
                return "WF"

        # Regular status
        if total_hours >= 7.0:
            return "PRESENT"
        elif 4.0 <= total_hours < 7.0:
            return "HALF_DAY"
        else:  # < 4 hours
            # If working on WO/PH/GH with <4 hours, keep the day type status
            if roster_shift_code in ["WO", "PH", "GH", "NH"]:
                if roster_shift_code == "WO":
                    return "WEEK_OFF"
                elif roster_shift_code == "NH":
                    return "NATIONAL_HOLIDAY"
                elif roster_shift_code == "PH":
                    return "PUBLIC_HOLIDAY"
                elif roster_shift_code == "GH":
                    return "GENERAL_HOLIDAY"
            return "ABSENT"

    # Fallback for edge cases (complete punch but no calculated hours)
    if has_complete_punch:
        return "PRESENT"  # Default to present if both punches exist

    return "ABSENT"


async def create_punch_record_response(
    punch_record: PunchRecord, session: AsyncSession, warning_message: str | None = None
) -> PunchRecordResponse:
    """Create PunchRecordResponse with enhanced shift information"""

    # Get shift information
    shift_info = await build_shift_info(punch_record.employee_id, punch_record.date, session)

    # Create response using the model data
    response_dict = {
        "punch_id": punch_record.punch_id,
        "employee_id": punch_record.employee_id,
        "date": punch_record.date,
        "punch_in": punch_record.punch_in,
        "punch_out": punch_record.punch_out,
        "total_hours": punch_record.total_hours,
        "lat": punch_record.lat,
        "long": punch_record.long,
        "expected_lat": punch_record.expected_lat,
        "expected_long": punch_record.expected_long,
        "location_validation_status": punch_record.location_validation_status,
        "distance_from_office": punch_record.distance_from_office,
        "geo_fence_radius": punch_record.geo_fence_radius,
        "regular_hours": punch_record.regular_hours,
        "overtime_hours": punch_record.overtime_hours,
        "break_time_taken": punch_record.break_time_taken,
        "punch_status": punch_record.punch_status,
        "is_late": punch_record.is_late,
        "is_early_out": punch_record.is_early_out,
        "is_holiday": punch_record.is_holiday,
        "is_weekend": punch_record.is_weekend,
        "device_type": punch_record.device_type,
        "remote_ip": str(punch_record.remote_ip) if punch_record.remote_ip else None,
        "warning_message": warning_message,
        "shift_info": shift_info,
        "created_at": punch_record.created_at,
        "updated_at": punch_record.updated_at,
    }

    return PunchRecordResponse(**response_dict)


@router.get("/status", response_model=PunchStatusResponse)
async def get_punch_status(
    request: Request,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),  # Use master for status check to avoid replication lag
    client_timezone: str = Query(None, alias="timezone", description="Client timezone (e.g., Asia/Kolkata)"),
    local_time: datetime = Query(None, description="Client local time for accurate shift calculation"),
):
    """Get current punch status for the authenticated employee with shift-aware date"""

    # Use spoofed local_time if provided, otherwise use server UTC time
    if local_time and client_timezone:
        # Convert local_time to UTC for calculations
        try:
            import pytz
            local_tz = pytz.timezone(client_timezone)
            if local_time.tzinfo is None:
                # Treat as naive local time and localize it
                localized_time = local_tz.localize(local_time)
            else:
                # Already timezone-aware
                localized_time = local_time.astimezone(local_tz)
            current_time = localized_time.astimezone(timezone.utc)
        except Exception as e:
            # Fallback to server time on error
            current_time = datetime.now(timezone.utc)
    else:
        current_time = datetime.now(timezone.utc)

    # Get shift-aware date using client timezone if provided
    shift_date = None
    shift = None
    shift_mapping_id = None
    debug_source = None

    if local_time and client_timezone:
        try:
            shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee_with_local_time(
                current_user.id, local_time, client_timezone, session
            )
            debug_source = f"client timezone: {client_timezone}, local_time: {local_time}"
        except Exception as e:
            # # print(f"⚠️ Error with client timezone calculation: {e}, falling back to UTC")
            shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
                current_user.id, current_time, session
            )
            debug_source = f"UTC fallback due to error: {e}"
    else:
        # Use server-side calculation as fallback
        try:
            shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
                current_user.id, current_time, session
            )
            debug_source = "server UTC (no client timezone provided)"
        except Exception as e:
            # # print(f"⚠️ Error in shift date calculation: {e}, using current date as fallback")
            shift_date = current_time.date()
            shift = None
            shift_mapping_id = None
            debug_source = f"fallback to current date due to error: {e}"
 
    # Holiday Override Logic for Punch Status
    # Check if the calculated shift_date is a holiday
    is_h, h_name, holiday_obj = await is_week_off_or_holiday(current_user.id, shift_date, session)
    is_actual_holiday = is_h and h_name and h_name.startswith("Holiday")
    
    # Pre-emptively fetch shift_info if it's a holiday
    holiday_shift_info = None
    if is_actual_holiday:
        actual_name = h_name.replace("Holiday: ", "") if "Holiday: " in h_name else h_name
        
        # Use the holiday object returned by is_week_off_or_holiday
        h_type_code = "GH"
        if holiday_obj:
            if hasattr(holiday_obj.type, "name"):
                h_type_code = holiday_obj.type.name
            else:
                h_type_code = str(holiday_obj.type).split('.')[-1]

        holiday_shift_info = ShiftInfoResponse(
            shift_id=None,
            shift_name=actual_name,
            shift_code=h_type_code,
            start_time="00:00",
            end_time="23:59",
            duration_hours=0.0,
            total_work_hours=0.0,
            is_overnight=False,
            shift_type=h_type_code,
            color_code="#e74c3c" if h_type_code == "PH" else "#f39c12", 
            assigned_from_roster=True,
            roster_date=shift_date,
            is_week_off=False,
            is_holiday=True,
            holiday_name=actual_name,
            roster_location=None,
        )

    # # print(f"🐛 STATUS DEBUG - Employee: {current_user.employee_id}")
    # # print(f"🐛 Server UTC time: {current_time}")
    # # print(f"🐛 Calculated shift date: {shift_date}")
    # # print(f"🐛 Calculation source: {debug_source}")

    # FIXED: Use the shift object already found by ShiftDateService instead of re-querying
    # This ensures we use the correct shift with proper rollover logic
    shift_info = holiday_shift_info # Use holiday info if found
    
    if not shift_info and shift:
        # Convert the shift object to ShiftInfoResponse format
        try:
            shift_info = ShiftInfoResponse(
                shift_id=shift.id,
                shift_name=shift.name,
                shift_code=shift.code,
                start_time=shift.start_time.strftime("%H:%M"),
                end_time=shift.end_time.strftime("%H:%M") if shift.end_time else None,
                duration_hours=shift.duration_hours,
                total_work_hours=shift.total_work_hours,
                is_overnight=shift.is_overnight,
                shift_type=shift.shift_type,
                color_code=shift.color_code,
                assigned_from_roster=True,
                roster_date=shift_date,  # Use the calculated shift date
                is_week_off=False,  # This would need to be checked from roster if needed
                roster_location=None,  # This would need to be fetched from roster if needed
            )
            # # print(f"✅ STATUS FIX: Using shift from ShiftDateService: {shift.name} for date {shift_date}")
        except Exception as e:
            # # print(f"Warning: Could not create shift info from ShiftDateService shift: {e}")
            # Fallback to build_shift_info if conversion fails
            try:
                from src.db.database import AsyncSessionLocal
                async with AsyncSessionLocal() as fresh_session:
                    shift_info = await build_shift_info(current_user.id, shift_date, fresh_session)
            except Exception as fallback_e:
                # # print(f"Warning: Fallback build_shift_info also failed: {fallback_e}")
                shift_info = None
    else:
        # # print(f"⚠️ STATUS DEBUG: No shift found by ShiftDateService, trying build_shift_info fallback")
        # Fallback to original logic if ShiftDateService didn't find a shift
        try:
            from src.db.database import AsyncSessionLocal
            async with AsyncSessionLocal() as fresh_session:
                shift_info = await build_shift_info(current_user.id, shift_date, fresh_session)
        except Exception as e:
            # # print(f"Warning: Could not fetch shift info via build_shift_info: {e}")
            shift_info = None

    # Get work location (with error handling)
    work_location = None
    try:
        from src.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as fresh_session:
            work_location = await get_employee_work_location(current_user.id, fresh_session)
    except Exception as e:
        # # print(f"Warning: Could not fetch work location: {e}")
        pass

    # Fetch punch record for the calculated shift date
    # This was missing and caused UnboundLocalError
    punch_record = await get_punch_record_for_shift_date(current_user.id, shift_date, session)

    # Calculate today's total hours
    today_total_hours = None
    if punch_record:
        if punch_record.total_hours:
            # Completed punch - use stored total hours
            today_total_hours = punch_record.total_hours
        elif punch_record.punch_in and not punch_record.punch_out:
            # Active punch - calculate elapsed time using current_time
            # This respects spoofed time if provided via local_time parameter
            elapsed = current_time - punch_record.punch_in
            elapsed_hours = Decimal(str(elapsed.total_seconds() / 3600))
            # Round to 2 decimal places
            today_total_hours = round(elapsed_hours, 2)

    # Create enhanced punch record response if exists
    current_punch_record = None
    
    # NEXT SHIFT LOGIC (RESTORED):
    # Runs BEFORE auto-expiration (Original Logic)
    
    if punch_record and punch_record.punch_out:
         # Shift is done.
         # 1. Reset display variables
         today_total_hours = None # Clear "Time Worked" as we are preparing for new shift
         punch_record = None # Hide the old punch from "Active" status
         
         # 2. Find Next Shift
         
         next_roster_query = (
              select(RosterEntry, Shift)
              .join(Shift, RosterEntry.shift_id == Shift.id, isouter=True) # Use Left Join to catch Week Offs (null shift)
              .where(
                  and_(
                      RosterEntry.employee_id == current_user.id,
                      RosterEntry.is_processed == True,
                      # Look for shifts starting today or future
                      RosterEntry.roster_date >= current_time.date()
                  )
              )
              .order_by(RosterEntry.roster_date.asc(), Shift.start_time.asc())
         )
         
         next_roster_result = await session.execute(next_roster_query)
         next_roster_entries = next_roster_result.all()
         
         # Find the first one that isn't the one we just finished
         next_shift_found = None
         next_shift_date = None
         next_roster_entry = None
         
         for entry, s in next_roster_entries:
              # Skip if it's the same shift we just finished
              if entry.roster_date == shift_date:
                   # Only skip if it's actually the same shift ID 
                   if s and shift and s.id == shift.id:
                        continue
              
              # Found it
              next_shift_found = s # Can be None (Week Off)
              next_shift_date = entry.roster_date
              next_roster_entry = entry
              break
         
         if next_roster_entry:
              # We found the next schedule (Shift or Week Off)!
              # Update shift_info to point to this new schedule
              try:
                   # Handle Week Off case
                   if next_shift_found is None:
                        # Create a "Week Off" dummy info
                        shift_info = ShiftInfoResponse(
                            shift_id=None,
                            shift_name="Week Off", 
                            shift_code="WO",
                            start_time="00:00",
                            end_time="23:59",
                            duration_hours=0,
                            total_work_hours=0,
                            is_overnight=False,
                            shift_type="Week Off", 
                            color_code="#808080",
                            assigned_from_roster=True,
                            roster_date=next_shift_date,
                            is_week_off=True,
                            roster_location=None,
                        )
                        print(f"🔄 SWITCHED TO NEXT SHIFT: WEEK OFF on {next_shift_date}")
                   else:
                        shift_info = ShiftInfoResponse(
                             shift_id=next_shift_found.id,
                             shift_name=next_shift_found.name,
                             shift_code=next_shift_found.code,
                             start_time=next_shift_found.start_time.strftime("%H:%M"),
                             end_time=next_shift_found.end_time.strftime("%H:%M") if next_shift_found.end_time else None,
                             duration_hours=next_shift_found.duration_hours,
                             total_work_hours=next_shift_found.total_work_hours,
                             is_overnight=next_shift_found.is_overnight,
                             shift_type=next_shift_found.shift_type,
                             color_code=next_shift_found.color_code,
                             assigned_from_roster=True,
                             roster_date=next_shift_date,
                             is_week_off=False,
                             roster_location=None,
                        )
                        print(f"🔄 SWITCHED TO NEXT SHIFT: {next_shift_found.name} on {next_shift_date}")
              except Exception as e:
                   print(f"⚠️ Error creating next shift info: {e}")

    # NEXT SHIFT LOGIC

    if punch_record:
        # AUTO-EXPIRATION CHECK (ZOMBIE PUNCHES - GLOBAL SAFETY NET)
        # Check 1: unconditional Safety Net (No Shift Required)
        # If a punch is open for > 14 hours, it is almost certainly a zombie session.
        # We expire it immediately to prevent blocking the user, even if roster data is missing.
        if punch_record.punch_in and not punch_record.punch_out:
             elapsed_safety = current_time - punch_record.punch_in
             elapsed_safety_hours = elapsed_safety.total_seconds() / 3600
             
             if elapsed_safety_hours > 14.0:
                  print(f"🐛 ZOMBIE CHECK: GLOBAL SAFETY NET TRIGGERED! Elapsed: {elapsed_safety_hours:.2f}h")
                  punch_record.punch_out = punch_record.punch_in + timedelta(hours=8.0) # Default cap
                  punch_record.punch_status = "AUTO_EXPIRED"
                  punch_record.validation_notes = (punch_record.validation_notes or "") + " | AUTO_EXPIRED_SAFETY_NET"
                  punch_record.calculate_total_hours()
                  
                  session.add(punch_record)
                  await session.commit()
                  await session.refresh(punch_record)
                  # Proceed with re-fetching or continue (record is now closed)
                  
        # Check 2: Shift-Specific Logic (Current Implementation)
        # Only runs if Check 1 didn't already close it
        if punch_record.punch_in and not punch_record.punch_out:
             # Calculate buffer deadline for this specific punch
             # We need the shift for THIS punch
             punch_shift_date = punch_record.date
             
             # Fetch shift for this punch
             punch_shift = None
             if shift and shift_date == punch_shift_date:
                  punch_shift = shift
             else:
                  # Need to query roster for the punch's date
                  roster_query_s = (
                       select(RosterEntry, Shift)
                       .join(Shift, RosterEntry.shift_id == Shift.id, isouter=True)
                       .where(
                            and_(
                                RosterEntry.employee_id == current_user.id,
                                RosterEntry.roster_date == punch_shift_date,
                                RosterEntry.is_processed == True,
                            )
                       )
                       .order_by(desc(RosterEntry.created_at))
                  )
                  roster_result_s = await session.execute(roster_query_s)
                  roster_data_s = roster_result_s.first()
                  if roster_data_s:
                       _, punch_shift = roster_data_s
             
             if punch_shift:
                  # Calculate deadline
                  allowed_start, allowed_end = ShiftValidationService._calculate_punch_out_window(punch_shift, punch_shift_date)

                  
                  # Re-use the Unified Logic from ShiftValidationService to get precise deadline datetime
                  # We can't access private methods easily, or just duplicate the simple logic here:
                  # Shift End DT + 4 hours
                  # Re-use the Unified Logic from ShiftValidationService to get precise deadline datetime
                  shift_end_dt = ShiftValidationService.get_shift_end_datetime(punch_shift_date, punch_shift)
                  buffer_deadline_dt = shift_end_dt + timedelta(hours=4) # Extended buffer
                  
                  # CRITICAL TIMING FIX: Compare Naive Local Times
                  # buffer_deadline_dt is Naive (Wall Clock Time of the Shift)
                  # We must compare it against the User's Current Wall Clock Time (local_time)
                  # Comparing in UTC without knowing the offset caused the deadline to be shifted by +5.5h (IST), failing the check.
                  
                  check_time = None
                  
                  if local_time:
                       # Best Case: Client provided their wall clock time
                       check_time = local_time.replace(tzinfo=None)
                  else:
                       # Check if we have a timezone to convert UTC
                       effective_timezone_str = client_timezone
                       
                       # If no client sent timezone, try to find one from Employee settings or Location
                       if not effective_timezone_str:
                           if current_user.timezone:
                               effective_timezone_str = current_user.timezone
                           elif work_location and work_location.timezone:
                               effective_timezone_str = work_location.timezone
                       
                       if effective_timezone_str:
                           # We know their timezone, convert server UTC to their wall clock
                           try:
                                import pytz
                                local_tz = pytz.timezone(effective_timezone_str)
                                check_time = current_time.astimezone(local_tz).replace(tzinfo=None)
                           except:
                                pass

                  # Debug prints
                  print(f"🐛 ZOMBIE CHECK (FIXED): Punch Date: {punch_shift_date}")
                  print(f"🐛 ZOMBIE CHECK (FIXED): Buffer Deadline (Local): {buffer_deadline_dt}")
                  print(f"🐛 ZOMBIE CHECK (FIXED): Check Time (Local): {check_time}")
                  print(f"🐛 ZOMBIE CHECK (FIXED): Fallback Current Time (UTC): {current_time}")
                  print(f"🐛 ZOMBIE CHECK (FIXED): Effective Timezone: {effective_timezone_str if 'effective_timezone_str' in locals() else 'None'}")

                  is_expired = False
                  
                  if check_time:
                       # Compare Naive Local Times (The correct way)
                       if check_time > buffer_deadline_dt:
                            is_expired = True
                  else:
                       # Fallback to absolute assumption (UTC is close enough?)
                       # NO. If we are here, we have NO idea what the local time is.
                       # If the shift ended at 03:00 local time, and buffer is +4h = 07:00 local time.
                       # But current UTC is 05:30 (11:00 Local).
                       # If we compare 05:30 > 07:00 -> False.
                       # But we should compare 11:00 > 07:00 -> True.
                       
                       # Conservative Safe Fallback: Assume a moderate negative offset if unknown?
                       # Or just FORCE usage of UTC for deadline if no timezone?
                       # If we treat 07:00 as UTC, that matches London.
                       
                       # Let's try to infer if the User is way past due even in UTC terms.
                       # But we can't be sure.
                       
                       # Given the persistent issue, we should try a "Global Default" timezone if still failing?
                       # Assuming Asia/Kolkata for this specific deployment context as a last resort?
                       # Or just warn in logs.
                       
                       # New Failure Mode Handling:
                       # If current UTC time is > (buffer_deadline treated as UTC), it is definitely expired (assuming user is east of UTC).
                       # But if user is East (IST), UTC time is behind Local Time.
                       # 11:00 IST = 05:30 UTC.
                       # 07:00 Deadline.
                       # 05:30 > 07:00 is False.
                       
                       # If we don't know timezone, we can't safely expire "close calls".
                       pass
                  
                  # Check against current time
                  if is_expired:
                       print("🐛 ZOMBIE CHECK: EXPIRED (Time Check)! Auto-closing...")
                  
                  # ROBUST FALLBACK: Relative Duration Check
                  # If timezone info is missing, absolute time comparison might result in False Negative.
                  # We check simply: Has the user been punched in longer than Shift + Buffer?
                  # This works in UTC perfectly.
                  
                  if not is_expired and punch_record.punch_in:
                       elapsed_since_punch = current_time - punch_record.punch_in
                       
                       # Calculate max allowed duration
                       # Shift Duration (e.g. 9h) + Buffer (4h) = 13h
                       shift_duration_hours = float(punch_shift.duration_hours or 0)
                       if shift_duration_hours == 0:
                            # Fallback if duration not set
                            if punch_shift.end_time and punch_shift.start_time:
                                 # This is naive if spanning days but good enough approximation for duration magnitude
                                 # Actually simpler: default to 9 hours standard
                                 shift_duration_hours = 9.0
                            else:
                                 shift_duration_hours = 9.0
                                 
                       max_allowed_hours = shift_duration_hours + 4.0 # 4 hour buffer
                       
                       elapsed_hours = elapsed_since_punch.total_seconds() / 3600
                       
                       print(f"🐛 ZOMBIE CHECK (DURATION): Elapsed: {elapsed_hours:.2f}h, Max Allowed: {max_allowed_hours:.2f}h")
                       
                       if elapsed_hours > max_allowed_hours:
                            is_expired = True
                            print("🐛 ZOMBIE CHECK: EXPIRED (Duration Check)! Auto-closing...")

                  if is_expired:
                       # EXPIRED!
                       # Auto-close
                       cap_hours = 8.0
                       if punch_shift.duration_hours:
                            cap_hours = float(punch_shift.duration_hours)
                       
                       punch_record.punch_out = punch_record.punch_in + timedelta(hours=cap_hours)
                       punch_record.punch_status = "AUTO_EXPIRED"
                       punch_record.validation_notes = (punch_record.validation_notes or "") + " | AUTO_EXPIRED_ON_STATUS_CHECK"
                       punch_record.calculate_total_hours()
                       
                       session.add(punch_record)
                       await session.commit()
                       await session.refresh(punch_record)
                       
                       # Set punch_record to None for the response so UI shows "Not Punched In"
                       # Or return it as closed punch
                       pass
                  else:
                       print("🐛 ZOMBIE CHECK: NOT EXPIRED YET")





        try:
            current_punch_record = await create_punch_record_response(punch_record, session)
        except Exception:
            pass

    # Fetch all punch records for the shift date to populate history
    history_records = []
    try:
        from src.db.database import AsyncSessionLocal
        async with AsyncSessionLocal() as fresh_session:
            history_query = (
                select(PunchRecord)
                .where(
                    and_(
                        PunchRecord.employee_id == current_user.id,
                        PunchRecord.date == shift_date
                    )
                )
                .order_by(PunchRecord.punch_in.asc())
            )
            history_result = await fresh_session.execute(history_query)
            history_records_objs = history_result.scalars().all()
            
            for h_rec in history_records_objs:
                try:
                    h_resp = await create_punch_record_response(h_rec, fresh_session)
                    history_records.append(h_resp)
                except Exception:
                    pass
    except Exception as history_error:
        print(f"⚠️ Error fetching punch history: {history_error}")

    # Prepare response
    response = PunchStatusResponse(
        # KEY CHANGE for Frontend: Only return true if we have a valid active punch
        # "active_punch" here is the variable that respects the buffer timeout
        is_punched_in=punch_record is not None
        and punch_record.punch_in is not None
        and punch_record.punch_out is None,
        current_punch_record=current_punch_record,
        today_total_hours=today_total_hours,
        shift_info=shift_info,
        history_records=history_records,
        # Legacy fields for backward compatibility
        shift_start_time=shift_info.start_time if shift_info else None,
        shift_end_time=shift_info.end_time if shift_info else None,
        expected_location=(
            {
                "lat": float(work_location.latitude),
                "long": float(work_location.longitude),
            }
            if work_location and work_location.latitude and work_location.longitude
            else None
        ),
        geo_fence_radius=100.0,  # Default radius, can be made configurable
    )

    return response


@router.post("/validate-location", response_model=PunchValidationResponse)
async def validate_punch_location_endpoint(
    request: Request,
    punch_request: PunchInRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Validate punch location before actual punch"""

    # Get work location
    work_location = await get_employee_work_location(current_user.id, session)

    if not work_location or not work_location.latitude or not work_location.longitude:
        return PunchValidationResponse(
            is_valid=False,
            validation_message="Work location not configured",
            distance_from_office=None,
            allowed_radius=100.0,
            shift_timing_valid=False,
            shift_message="Cannot validate without work location",
        )

    # Validate location
    is_location_valid, distance = validate_punch_location(
        punch_request.location.lat,
        punch_request.location.long,
        float(work_location.latitude),
        float(work_location.longitude),
        100.0,  # Default radius
    )

    # Get shift information for timing validation using enhanced validation service
    current_punch_time = datetime.now(timezone.utc)
    settings = get_settings()

    # Get shift-aware date and shift information
    shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
        current_user.id, current_punch_time, session
    )

    shift_timing_valid = True
    shift_message = "Within shift timing"

    if shift:
        # Use the new validation service for punch in validation
        validation_result, message, allowed_start, allowed_end = (
            ShiftValidationService.validate_punch_in(shift, current_punch_time, shift_date)
        )

        # Handle validation based on enforcement mode
        if settings.enforce_shift_timing:
            # Strict mode - mark as invalid if outside timing
            if validation_result in [
                ShiftValidationResult.TOO_EARLY,
                ShiftValidationResult.TOO_LATE,
            ]:
                shift_timing_valid = False
                shift_message = message
            else:
                shift_timing_valid = True
                shift_message = message
        else:
            # Lenient mode - always valid but show warnings
            if validation_result in [
                ShiftValidationResult.TOO_EARLY,
                ShiftValidationResult.TOO_LATE,
            ]:
                shift_timing_valid = True  # Allow but with warning
                shift_message = f"⚠️ TIMING WARNING: {message}. Punch allowed for new system setup."
            elif validation_result == ShiftValidationResult.GENERAL_SHIFT_ALLOWED:
                shift_timing_valid = True
                shift_message = "General shift - punching allowed at any time"
            elif validation_result == ShiftValidationResult.NON_WORKING_DAY_ALLOWED:
                shift_timing_valid = True
                shift_message = f"Non-working day - {message}"
            else:
                shift_timing_valid = True
                shift_message = message

    return PunchValidationResponse(
        is_valid=is_location_valid and shift_timing_valid,
        validation_message=(
            "Valid punch location and timing"
            if is_location_valid and shift_timing_valid
            else "Invalid punch"
        ),
        distance_from_office=distance,
        allowed_radius=100.0,
        shift_timing_valid=shift_timing_valid,
        shift_message=shift_message,
    )


# Helper function to check for completed punches
async def _check_completed_punch_exists(employee_id: UUID, punch_date: date, session: AsyncSession) -> bool:
    """
    Check if a completed punch exists for the employee on the given date.
    Used to determine if we should roll over to a new shift/day.
    """
    query = select(PunchRecord).where(
        and_(
            PunchRecord.employee_id == employee_id,
            PunchRecord.date == punch_date,
            PunchRecord.punch_out.isnot(None) # Must have a punch out
        )
    )
    result = await session.execute(query)
    punch = result.first()
    return punch is not None

@router.post("/in", response_model=PunchRecordResponse)
async def punch_in(
    request: Request,
    punch_request: PunchInRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Punch in with geo-location validation and shift-aware date calculation"""

    # Add validation
    if punch_request.location:
        validate.validate_required_field(punch_request.location.lat, "Latitude")
        validate.validate_required_field(punch_request.location.long, "Longitude")

    # Use client-provided time if available, otherwise use server time
    if punch_request.punch_time:
        punch_time = punch_request.punch_time
    elif punch_request.local_time and punch_request.timezone:
        # Enable Time Travel / Local Time Priority:
        try:
             tz = TimezoneService.get_timezone_by_name(punch_request.timezone)
             punch_time = TimezoneService.convert_employee_to_utc(punch_request.local_time, tz)
             # print(f"🕒 PUNCH_IN: Deriving Punch Time from Local: {punch_request.local_time} -> {punch_time}")
        except Exception as e:
            # print(f"⚠️ PUNCH_IN: Error deriving punch time from local: {e}")
            punch_time = datetime.now(timezone.utc)
    else:
        punch_time = datetime.now(timezone.utc)

    # Ensure punch_time is timezone-aware
    if punch_time.tzinfo is None:
        punch_time = punch_time.replace(tzinfo=timezone.utc)

    # Validate and process client timezone for global deployment
    validated_timezone = TimezoneService.process_client_timezone(
        punch_request.timezone, current_user.employee_id
    )

    # Get shift-aware date and shift information
    # Use client-provided timezone and local time if available
    # --- SHIFT DATE CALCULATION & CROSSOVER FIX ---
    if punch_request.local_time and validated_timezone:
        shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee_with_local_time(
            current_user.id, punch_request.local_time, validated_timezone, session
        )
        debug_info = f"Used client local time: {punch_request.local_time} in {validated_timezone}"
    else:
        shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
            current_user.id, punch_time, session, validated_timezone
        )
        debug_info = ShiftDateService.explain_shift_date_calculation(punch_time, shift)

    # Calculate calendar date from punch time in employee timezone
    if punch_request.local_time and validated_timezone:
        calendar_date = punch_request.local_time.date()
    else:
        employee_timezone_obj = TimezoneService.get_timezone_by_name(validated_timezone)
        employee_local_punch_time = TimezoneService.convert_utc_to_employee_timezone(punch_time, employee_timezone_obj)
        calendar_date = employee_local_punch_time.date()
        # # print(f"🐛 Using server punch_time for calendar date: {calendar_date}")

    # print(f"🐛 PUNCH IN DEBUG - Employee: {current_user.employee_id}")
    # print(f"🐛 Punch time: {punch_time}")
    # print(f"🐛 Calendar date: {calendar_date}")
    # print(f"🐛 Calculated shift date: {shift_date}")
    # print(f"🐛 Shift info: {shift.name if shift else 'No shift'}")
    # print(f"🐛 Debug: {debug_info}")

    # Use shift_date for consistency with the new storage logic
    existing_punch = await get_punch_record_for_shift_date(current_user.id, shift_date, session)

    # If an incomplete punch exists on this shift date → DO NOT block.
    if existing_punch and existing_punch.punch_in and not existing_punch.punch_out:

        # Mark older punch as requiring HR regularization (only once)
        note = "INCOMPLETE_NEEDS_REGULARIZATION"
        existing_notes = existing_punch.validation_notes or ""
        if note not in existing_notes:
            sep = " | " if existing_notes else ""
            existing_punch.validation_notes = existing_notes + sep + note
            await session.commit()
    # Get work location for geo-validation
    work_location = await get_employee_work_location(current_user.id, session)

    # Validate shift timing using enhanced validation service
    location_warning = None
    settings = get_settings()

    if shift:
        # Use the new validation service with shift-aware date
        validation_result, message, allowed_start, allowed_end = (
            ShiftValidationService.validate_punch_in(shift, punch_time, shift_date)
        )

        # Handle validation results based on enforcement flag
        if settings.enforce_shift_timing:
            # Strict enforcement - block invalid punches
            if validation_result == ShiftValidationResult.TOO_EARLY:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
            elif validation_result == ShiftValidationResult.TOO_LATE:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
        else:
            # Lenient mode - allow with warnings
            if validation_result == ShiftValidationResult.TOO_EARLY:
                location_warning = (
                    f"⚠️ TIMING WARNING: {message}. Punch allowed for new system setup."
                )
                # # print(f"⚠️ PUNCH TIMING WARNING - {message}")
            elif validation_result == ShiftValidationResult.TOO_LATE:
                location_warning = (
                    f"⚠️ TIMING WARNING: {message}. Punch allowed for new system setup."
                )
                # # print(f"⚠️ PUNCH TIMING WARNING - {message}")

        if validation_result == ShiftValidationResult.NON_WORKING_DAY_ALLOWED:
            # Add warning for non-working day punch
            additional_warning = f"Non-working day punch: {message}"
            location_warning = (
                f"{location_warning}. {additional_warning}"
                if location_warning
                else additional_warning
            )

    # Get client IP
    client_ip = request.client.host if request.client else None

    # Create new punch record with actual calendar date (not shift date)
    punch_record = PunchRecord(
        employee_id=current_user.id,
        date=shift_date,  # Use shift date to ensure consistency with Night Shift rollover
        punch_in=punch_time,
        lat=Decimal(str(punch_request.location.lat)),
        long=Decimal(str(punch_request.location.long)),
        device_type=punch_request.device.device_type,
        device_info=punch_request.device.device_info,
        remote_ip=client_ip,
        created_by_id=current_user.id,
    )

    # Set shift mapping ID (fix for null shift_mapping_id issue)
    if shift_mapping_id:
        punch_record.shift_mapping_id = shift_mapping_id
        # # print(f"🐛 Set shift_mapping_id: {shift_mapping_id}")
    else:
        pass
        # # print("🐛 No shift mapping ID found - shift from roster or no shift")

    # Set expected location and validate
    if work_location and work_location.latitude and work_location.longitude:
        punch_record.expected_lat = work_location.latitude
        punch_record.expected_long = work_location.longitude
        punch_record.work_location_id = work_location.id

        # Validate geo-location
        punch_record.validate_geo_location(100.0)  # 100m radius

        # Check if location validation failed and create warning
        if punch_record.location_validation_status == "INVALID":
            location_warning = f"Location validation failed: {punch_record.validation_notes}. Punch allowed with warning."

    else:
        punch_record.location_validation_status = "NO_LOCATION"
        punch_record.validation_notes = "Work location not configured - punch allowed with warning"
        location_warning = (
            "Work location not configured. Please contact HR to set up your work location."
        )


    # Add audit log entry with location warning if applicable
    audit_details = {
        "location": {
            "lat": float(punch_request.location.lat),
            "long": float(punch_request.location.long),
        },
        "device": punch_request.device.dict(),
        "notes": punch_request.notes,
        "validation_status": punch_record.location_validation_status,
        "distance_from_office": (
            float(punch_record.distance_from_office) if punch_record.distance_from_office else None
        ),
        "punch_time_source": "CLIENT" if punch_request.punch_time else "SERVER",
        "client_provided_time": (
            punch_request.punch_time.isoformat() if punch_request.punch_time else None
        ),
        "shift_date_calculation": debug_info,
        "shift_date": shift_date.isoformat(),
        "calculated_shift_name": shift.name if shift else None,
    }

    if location_warning:
        audit_details["location_warning"] = location_warning
        audit_details["warning_type"] = "LOCATION_VALIDATION_FAILED"

    punch_record.update_audit_log("PUNCH_IN", audit_details, current_user.id)

    # Save to database
    session.add(punch_record)
    await session.commit()

    # Audit punch in operation
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.CREATE,
        resource_type="punch_record",
        resource_id=str(punch_record.punch_id),
        module=ModuleEnum.ATTENDANCE,
        request=request,
        details={
            "action": "punch_in",
            "shift_date": str(shift_date),
            "punch_time": punch_time.isoformat(),
            "location_status": punch_record.location_validation_status,
            "shift_name": shift.name if shift else "No shift assigned",
        },
    )

    # Query the record back to ensure it's properly attached to session using correct shift date
    saved_punch = await get_punch_record_for_shift_date(current_user.id, shift_date, session)
    if not saved_punch:
        raise HTTPException(status_code=500, detail="Failed to save punch record")

    # Commit the transaction
    await session.commit()

    # # print(f"✅ PUNCH IN SUCCESS - Saved with shift date: {shift_date}")
    return await create_punch_record_response(saved_punch, session, location_warning)


@router.post("/out", response_model=PunchRecordResponse)
async def punch_out(
    request: Request,
    punch_request: PunchOutRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Punch out with work hours calculation and shift-aware date handling"""

    # Add validation
    if punch_request.location:
        validate.validate_required_field(punch_request.location.lat, "Latitude")
        validate.validate_required_field(punch_request.location.long, "Longitude")

    # Use client-provided time if available, otherwise use server time
    if punch_request.punch_time:
        punch_time = punch_request.punch_time
    elif punch_request.local_time and punch_request.timezone:
        # Enable Time Travel / Local Time Priority:
        # If punch_time (UTC) is not sent, but local_time IS, derive UTC from local.
        try:
             tz = TimezoneService.get_timezone_by_name(punch_request.timezone)
             # local_time is naive from Pydantic (usually), so we treat it as in 'tz'
             # Then convert to UTC
             punch_time = TimezoneService.convert_employee_to_utc(punch_request.local_time, tz)
             # print(f"🕒 Deriving Punch Time from Local: {punch_request.local_time} -> {punch_time}")
        except Exception as e:
            # print(f"⚠️ Error deriving punch time from local: {e}")
            punch_time = datetime.now(timezone.utc)
    else:
        punch_time = datetime.now(timezone.utc)

    # Ensure punch_time is timezone-aware
    if punch_time.tzinfo is None:
        punch_time = punch_time.replace(tzinfo=timezone.utc)

    # Validate and process client timezone for global deployment
    validated_timezone = TimezoneService.process_client_timezone(
        punch_request.timezone, current_user.employee_id
    )

    # Get shift-aware date and shift information
    # Use client-provided timezone and local time if available
    if punch_request.local_time and validated_timezone:
        shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee_with_local_time(
            current_user.id, punch_request.local_time, validated_timezone, session
        )
        debug_info = f"Used client local time: {punch_request.local_time} in {validated_timezone}"
    else:
        shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
            current_user.id, punch_time, session, validated_timezone
        )
        debug_info = ShiftDateService.explain_shift_date_calculation(punch_time, shift)

    # print(f"🐛 PUNCH OUT DEBUG - Employee: {current_user.employee_id}")
    # print(f"🐛 Punch time: {punch_time}")
    # print(f"🐛 Calculated shift date: {shift_date}")
    # print(f"🐛 Debug: {debug_info}")

    # For punch-out, find the most recent punch-in record without punch-out for the current shift date
    # This handles overnight shifts correctly and filters by shift date
    punch_record = await get_most_recent_incomplete_punch(current_user.id, session, shift_date)

    # Fallback: If not found, try without date filter (for overnight shift edge cases)
    if not punch_record:
        punch_record = await get_most_recent_incomplete_punch(current_user.id, session, None)

    if not punch_record or not punch_record.punch_in:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No active punch in record found. Please punch in first.",
        )

    # TIMEZONE FIX: Detect and correct negative duration issues
    if punch_record.punch_in and punch_time <= punch_record.punch_in:
        # print("🚨 TIMEZONE_FIX: Detected potential timezone issue!")
        # print(f"   punch_in: {punch_record.punch_in}")
        # print(f"   punch_out (original): {punch_time}")

        # If punch_out is earlier than punch_in, assume client sent local time instead of UTC
        # Get employee timezone and correct the conversion

        employee_timezone = await TimezoneService.get_employee_timezone(current_user.id, session)

        if employee_timezone and employee_timezone != "UTC":
            import pytz

            try:
                # Assume punch_time was sent as local time, convert to UTC
                local_tz = pytz.timezone(employee_timezone)
                if punch_time.tzinfo is None:
                    # Treat as naive local time
                    local_time = local_tz.localize(punch_time.replace(tzinfo=None))
                else:
                    # Treat as incorrectly labeled UTC time that's actually local time
                    local_time = local_tz.localize(punch_time.replace(tzinfo=None))

                corrected_punch_time = local_time.astimezone(timezone.utc)

                # print(f"   punch_out (corrected): {corrected_punch_time}")
                # print(f"   Employee timezone: {employee_timezone}")

                # Only use corrected time if it makes sense (after punch_in)
                if corrected_punch_time > punch_record.punch_in:
                    punch_time = corrected_punch_time
                    # # print("   ✅ Using corrected punch_out time")
                else:
                    # # print("   ⚠️ Corrected time still invalid, using server time")
                    punch_time = datetime.now(timezone.utc)

            except Exception as e:
                # # print(f"   ❌ Timezone correction failed: {e}")
                # # print("   ⚠️ Using server time as fallback")
                punch_time = datetime.now(timezone.utc)

    if punch_record.punch_out:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already punched out for today.",
        )

    # Validate shift timing for punch out using enhanced validation service
    settings = get_settings()

    # CRITICAL FIX: Validate against the ORIGINAL shift based on punch_record.date
    # Do not use the 'shift' variable calculated from current time/local time, as it might be the NEXT day's shift.
    original_shift_date = punch_record.date
    original_shift = None
    
    # Fetch the original shift from roster
    roster_query = (
        select(RosterEntry, Shift)
        .join(Shift, RosterEntry.shift_id == Shift.id, isouter=True)
        .where(
            and_(
                RosterEntry.employee_id == current_user.id,
                RosterEntry.roster_date == original_shift_date,
                RosterEntry.is_processed == True,
            )
        )
        .order_by(desc(RosterEntry.created_at))
    )
    roster_result = await session.execute(roster_query)
    roster_data = roster_result.first()
    
    if roster_data:
        _, original_shift = roster_data
    
    # If no shift found in roster (or no shift object), try to use the one we found earlier IF dates match
    if not original_shift and shift and shift_date == original_shift_date:
        original_shift = shift
        
    # Proceed with validation if we have a shift
    if original_shift:
        # Use the new validation service with the ORIGINAL shift date
        validation_result, message, allowed_start, allowed_end = (
            ShiftValidationService.validate_punch_out(
                original_shift, punch_time, original_shift_date, punch_record.punch_in
            )
        )

        # Handle validation results - always block TOO_LATE (beyond 4-hour buffer)
        if validation_result == ShiftValidationResult.TOO_LATE:
            # AUTO-EXPIRE LOGIC
            # If punch is too late, we cap the hours and auto-expire the session
            # This allows the user to start their new shift immediately
            
            # Default cap to shift duration or 8 hours
            cap_hours = 8.0
            if original_shift.duration_hours:
                cap_hours = float(original_shift.duration_hours)
                
            # Set punch out time to start + cap
            capped_punch_out = punch_record.punch_in + timedelta(hours=cap_hours)
            
            punch_record.punch_out = capped_punch_out
            punch_record.punch_status = "AUTO_EXPIRED"
            punch_record.validation_notes = (punch_record.validation_notes or "") + f" | AUTO_EXPIRED: Late checkout ({message})"
            punch_record.calculate_total_hours()
            
            # Save and commit immediately
            session.add(punch_record)
            await session.commit()
            
            # Return specific error to frontend to trigger refresh/notify user
            # We raise 400 so the user knows their previous session was closed
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Attendance session expired. Your previous shift ({original_shift_date}) has been auto-closed because the punch-out time exceeded the allowed limit. You can now punch in for your new shift."
            )
            
        elif validation_result == ShiftValidationResult.TOO_EARLY:
            # This should never happen now (no early restrictions), but keep for safety
            punch_record.validation_notes = f"Early punch out: {message}"

    # Update punch out details
    
    # Calculate duration
    duration = punch_time - punch_record.punch_in
    duration_hours = duration.total_seconds() / 3600.0

    # Auto-Expire if duration is ridiculous (e.g. 448 hours)
    HARD_CAP_HOURS = 20.0
    capped_message = None
    
    if duration_hours > HARD_CAP_HOURS:
        # User forgot to punch out and is doing it way too late.
        # Cap the session and mark as expired.
        # Get shift duration to cap reasonably
        max_duration = 8.0 # Default
        if shift and shift.duration_hours:
             max_duration = float(shift.duration_hours)
        
        # Override punch_out time
        punch_record.punch_out = punch_record.punch_in + timedelta(hours=max_duration)
        punch_record.punch_status = "AUTO_EXPIRED"
        punch_record.validation_notes = (punch_record.validation_notes or "") + f" | LATE_OUT_CAPPED (Attempted: {duration_hours:.2f}h)"
        
        capped_message = f"Session expired (exceeded {HARD_CAP_HOURS}h). Hours capped at {max_duration}h."
    else:
        punch_record.punch_out = punch_time
        # Keep existing validation notes or status unless overridden below
    punch_record.break_time_taken = (
        Decimal(str(punch_request.break_time_taken)) if punch_request.break_time_taken else None
    )

    # Update location if provided
    location_warning = None
    if punch_request.location:
        punch_record.lat = Decimal(str(punch_request.location.lat))
        punch_record.long = Decimal(str(punch_request.location.long))

        # Re-validate location for punch out
        if punch_record.expected_lat and punch_record.expected_long:
            punch_record.validate_geo_location(100.0)

            # Check if location validation failed and create warning
            if punch_record.location_validation_status == "INVALID":
                location_warning = f"Location validation failed for punch out: {punch_record.validation_notes}. Punch allowed with warning."
        else:
            location_warning = "Work location not configured for punch out validation."

    # Calculate total hours
    punch_record.calculate_total_hours()

    # Use shift for overtime calculation
    if shift:
        shift_hours = shift.total_work_hours

        if punch_record.total_hours and punch_record.total_hours > shift_hours:
            punch_record.overtime_hours = punch_record.total_hours - Decimal(str(shift_hours))
            punch_record.regular_hours = Decimal(str(shift_hours))
        else:
            punch_record.regular_hours = punch_record.total_hours
            punch_record.overtime_hours = Decimal("0.00")

    # Check for comp off eligibility if work was done on WO shift or public holiday (use shift date)
    # print("🚫 COMP_OFF_DEBUG: Starting comp-off eligibility check...")
    # print(f"🚫 COMP_OFF_DEBUG: Total hours worked: {punch_record.total_hours}")
    # print("🚫 COMP_OFF_DEBUG: Minimum required: 4.0 hours")
    # print(
    #     f"🚫 COMP_OFF_DEBUG: Meets hour requirement: {punch_record.total_hours and punch_record.total_hours >= Decimal('4.0')}"
    # )

    if punch_record.total_hours and punch_record.total_hours >= Decimal("4.0"):
        # # print("🚫 COMP_OFF_DEBUG: ✅ Hour requirement met, checking work type...")
        try:
            # Create comp off approval request using the new approval-based system
            from src.services.compoff_service import (
                auto_generate_compoff_credit_request,
                get_work_type,
            )

            # Check if this qualifies for comp-off (WO shifts or any Holiday)
            is_wo_shift = False
            is_holiday_work = False

            # 1. Roster-based check (primarily for WO shifts)
            roster_result = await session.execute(
                select(RosterEntry)
                .where(
                    and_(
                        RosterEntry.employee_id == current_user.id,
                        RosterEntry.roster_date == shift_date,
                    )
                )
                .order_by(desc(RosterEntry.created_at))
                .limit(1)
            )
            roster_entry = roster_result.scalar_one_or_none()

            if roster_entry:
                is_wo_shift = roster_entry.shift_code == "WO"
                # Check if roster explicitly says it's a holiday (GH/PH)
                if roster_entry.shift_code in ["GH", "PH", "Gazetted Holiday", "Public Holiday"]:
                    is_holiday_work = True

            # 2. Dynamic holiday check (Backup in case roster has a regular shift on a holiday)
            if not is_holiday_work:
                is_h, h_name, h_obj = await is_week_off_or_holiday(current_user.id, shift_date, session)
                if is_h and h_name and h_name.startswith("Holiday"):
                    # Only mandatory holidays (not OPTIONAL) qualify for auto-comp-off
                    # Only mandatory holidays (not OPTIONAL) qualify for auto-comp-off
                    if h_obj and h_obj.type != HolidayType.OPTIONAL:
                        is_holiday_work = True

            # REQUIREMENT: Comp-off for WO shifts and ALL holidays (GH/PH)
            if is_wo_shift:
                work_type = "WO_SHIFT"
                should_create_compoff = True
            elif is_holiday_work:
                work_type = "HOLIDAY"
                should_create_compoff = True
            else:
                work_type = "REGULAR"
                should_create_compoff = False

            # print(f"🚫 COMP_OFF_DEBUG: Work type determined: {work_type}")
            # print(f"🚫 COMP_OFF_DEBUG: Should create comp-off: {should_create_compoff}")
            # print(f"🚫 COMP_OFF_DEBUG: Eligibility criteria: (WO shift mapped: {is_wo_shift})")
            # print(f"🚫 COMP_OFF_DEBUG: Grade eligibility will be checked in auto_generate_compoff_credit_request (M0, M1, M2, M3 only)")

            if should_create_compoff:
                # # print("🚫 COMP_OFF_DEBUG: ✅ Creating comp-off approval request...")
                # Convert punch times to datetime objects for the approval service
                punch_in_dt = datetime.combine(shift_date, punch_record.punch_in.time())
                punch_out_dt = datetime.combine(shift_date, punch_record.punch_out.time())

                # Create comp-off approval request
                try:
                    result = await auto_generate_compoff_credit_request(
                        session=session,
                        employee_id=current_user.id,
                        punch_in=punch_in_dt,
                        punch_out=punch_out_dt,
                        work_type=work_type,
                        source_punch_id=punch_record.punch_id,
                    )
                except Exception as e:
                    # # print(f"Error creating compoff request: {e}")
                    import traceback

                    # traceback.print_exc()
                    result = None

                if result:
                    hours_worked = float(punch_record.total_hours)
                    credits = float(result.credit_amount)

                    # Add to audit log with specific work type
                    if work_type == "WO_SHIFT":
                        comp_off_type = "week-off shift"
                    elif work_type == "HOLIDAY":
                        comp_off_type = "holiday"
                    else:
                        comp_off_type = work_type.lower().replace("_", " ")

                    punch_record.validation_notes = f"Comp-off approval request submitted: {credits} credit(s) for working {hours_worked}hrs on {comp_off_type}"
                    # print("🚫 COMP_OFF_DEBUG: ✅ SUCCESS! Comp-off approval request created:")
                    # print(f"  🚫 Employee: {current_user.employee_id}")
                    # print(f"  🚫 Date: {shift_date}")
                    # print(f"  🚫 Credits: {credits}")
                    # print(f"  🚫 Hours worked: {hours_worked}")
                    # print(f"  🚫 Work type: {comp_off_type}")
                    # print(f"  🚫 Result ID: {result.id}")
                else:
                    if work_type == "WO_SHIFT":
                        comp_off_type = "week-off shift"
                    elif work_type == "HOLIDAY":
                        comp_off_type = "holiday"
                    else:
                        comp_off_type = work_type.lower().replace("_", " ")

                    punch_record.validation_notes = f"{comp_off_type.title()} work detected but comp-off request creation failed"
                    # print(
                    #     f"🚫 COMP_OFF_DEBUG: ❌ FAILED! Comp-off request creation failed for {comp_off_type} work"
                    # )
            else:
                pass
                # print(
                #     "🚫 COMP_OFF_DEBUG: ❌ NOT ELIGIBLE: No WO shift mapped in roster, no comp-off will be created"
                # )

        except Exception as e:
            # print(f"🚫 COMP_OFF_DEBUG: ❌ EXCEPTION: Could not create comp off balance: {e}")
            import traceback

            # traceback.print_exc()
            punch_record.validation_notes = f"Work detected - Comp off creation failed: {str(e)}"
    else:
        pass
        # print("🚫 COMP_OFF_DEBUG: ❌ NOT ELIGIBLE: Hours requirement not met")
        # if not punch_record.total_hours:
        #     print("  🚫 Reason: No total_hours calculated")
        # else:
        #     print(f"  🚫 Reason: {punch_record.total_hours} < 4.0 hours minimum")

    # Add audit log entry with location warning if applicable
    audit_details = {
        "location": (
            {"lat": float(punch_request.location.lat), "long": float(punch_request.location.long)}
            if punch_request.location
            else None
        ),
        "device": punch_request.device.dict(),
        "break_time_taken": (
            float(punch_request.break_time_taken) if punch_request.break_time_taken else None
        ),
        "total_hours": (float(punch_record.total_hours) if punch_record.total_hours else None),
        "notes": punch_request.notes,
        "validation_status": punch_record.location_validation_status,
        "distance_from_office": (
            float(punch_record.distance_from_office) if punch_record.distance_from_office else None
        ),
        "punch_time_source": "CLIENT" if punch_request.punch_time else "SERVER",
        "client_provided_time": (
            punch_request.punch_time.isoformat() if punch_request.punch_time else None
        ),
        "shift_date_calculation": debug_info,
        "shift_date": shift_date.isoformat(),
        "calculated_shift_name": shift.name if shift else None,
    }

    if location_warning:
        audit_details["location_warning"] = location_warning
        audit_details["warning_type"] = "LOCATION_VALIDATION_FAILED"

    punch_record.update_audit_log("PUNCH_OUT", audit_details, current_user.id)

    await session.commit()
    await session.refresh(punch_record)

    # Audit punch out operation
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.UPDATE,
        resource_type="punch_record",
        resource_id=str(punch_record.punch_id),
        module=ModuleEnum.ATTENDANCE,
        request=request,
        details={
            "action": "punch_out",
            "shift_date": str(shift_date),
            "punch_time": punch_time.isoformat(),
            "total_hours": str(punch_record.total_hours) if punch_record.total_hours else None,
            "location_status": punch_record.location_validation_status,
            "location_warning": location_warning,
        },
    )

    # Commit the transaction
    await session.commit()

    # Combine warnings
    final_warning = location_warning
    if capped_message:
        if final_warning:
            final_warning += f" | {capped_message}"
        else:
            final_warning = capped_message

    # # print(f"✅ PUNCH OUT SUCCESS - Completed for shift date: {shift_date}")
    return await create_punch_record_response(punch_record, session, final_warning)


@router.get("/history", response_model=AttendanceHistoryResponse)
async def get_attendance_history(
    request: Request,
    query: AttendanceHistoryQuery = Depends(),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_read_session),  # Use read replica for history
):
    """Get attendance history for the authenticated employee including roster dates without punches"""

    # Set default date range if not provided
    end_date = query.end_date or date.today()
    start_date = query.start_date or date(end_date.year, end_date.month, 1)

    # Fetch punch records for the date range (convert to dict for quick lookup)
    # Load regularization_request relationship to check for CLIENT_HOLIDAY
    punch_query = select(PunchRecord).options(
        selectinload(PunchRecord.regularization_request)
    ).where(
        and_(
            PunchRecord.employee_id == current_user.id,
            PunchRecord.date >= start_date,
            PunchRecord.date <= end_date,
        )
    )
    punch_result = await session.execute(punch_query)
    punch_records_dict = {punch.date: punch for punch in punch_result.scalars().all()}

    # Fetch roster entries for the date range
    roster_query = select(RosterEntry).where(
        and_(
            RosterEntry.employee_id == current_user.id,
            RosterEntry.roster_date >= start_date,
            RosterEntry.roster_date <= end_date,
        )
    )
    roster_result = await session.execute(roster_query)
    roster_entries = {entry.roster_date: entry for entry in roster_result.scalars().all()}

    # Fetch approved leaves for the date range
    leave_query = select(LeaveApplication).where(
        and_(
            LeaveApplication.employee_id == current_user.id,
            LeaveApplication.status == LeaveStatus.APPROVED,
            LeaveApplication.start_date <= end_date,
            LeaveApplication.end_date >= start_date,
        )
    )
    leave_result = await session.execute(leave_query)
    approved_leaves = leave_result.scalars().all()

    # Create a set of dates with approved leaves
    leave_dates = set()
    for leave_app in approved_leaves:
        curr_d = leave_app.start_date
        while curr_d <= leave_app.end_date:
            if start_date <= curr_d <= end_date:
                leave_dates.add(curr_d)
            curr_d += timedelta(days=1)

    # NEW: Fetch holidays for the date range and employee's location
    # Get employee state
    loc_id = current_user.work_location_id or current_user.base_location_id
    emp_state = None
    if loc_id:
        loc_res = await session.execute(select(Location.state).where(Location.id == loc_id))
        emp_state = loc_res.scalar_one_or_none()

    # Fetch holidays
    holiday_filters = [
        and_(
            Holiday.holiday_date >= start_date,
            Holiday.holiday_date <= end_date,
            Holiday.is_active == True
        )
    ]
    if emp_state:
        holiday_filters.append(
            or_(
                func.cardinality(Holiday.state) == 0,
                Holiday.state.any(emp_state),
                Holiday.state.any("All States")
            )
        )
    else:
        holiday_filters.append(func.cardinality(Holiday.state) == 0)

    holiday_query = select(Holiday).where(and_(*holiday_filters))
    holiday_result = await session.execute(holiday_query)
    holidays_dict = {h.holiday_date: h for h in holiday_result.scalars().all()}

    # Get all unique dates from BOTH roster entries AND punch records
    all_dates = set(roster_entries.keys()) | set(punch_records_dict.keys())
    all_dates = sorted(all_dates, reverse=True)

    # Calculate total count before pagination
    total_count = len(all_dates)

    # Apply pagination to dates
    offset = (query.page - 1) * query.page_size
    paginated_dates = all_dates[offset : offset + query.page_size]

    # Convert to attendance records format
    attendance_records = []
    for attendance_date in paginated_dates:
        # Get roster entry and punch record for this date
        roster_entry = roster_entries.get(attendance_date)
        punch_record = punch_records_dict.get(attendance_date)
        # Determine shift code: Roster -> Holiday -> None
        roster_shift_code = roster_entry.shift_code if roster_entry else None
        
        # Check if it's a holiday dynamically
        holiday_obj = holidays_dict.get(attendance_date)
        if holiday_obj and (not roster_shift_code or roster_shift_code in ["GENERAL", "MORNING", "NOON", "EVENING", "NIGHT"]):
            # Use holiday category if roster is generic or missing
            roster_shift_code = holiday_obj.category.value if hasattr(holiday_obj.category, "value") else str(holiday_obj.category)

        # Check if user has approved leave for this date
        has_approved_leave = attendance_date in leave_dates

        # Calculate attendance status
        if punch_record:
            # Has punch record - use full calculation
            attendance_status = calculate_attendance_status(
                punch_record, roster_shift_code=roster_shift_code, has_approved_leave=has_approved_leave
            )

            attendance_record = AttendanceRecordResponse(
                id=punch_record.punch_id,
                employee_id=punch_record.employee_id,
                attendance_date=punch_record.date,
                first_punch_in=punch_record.punch_in,
                last_punch_out=punch_record.punch_out,
                total_hours_worked=punch_record.total_hours,
                regular_hours=punch_record.regular_hours,
                overtime_hours=punch_record.overtime_hours,
                break_time_taken=punch_record.break_time_taken,
                attendance_status=attendance_status,
                punch_status=punch_record.punch_status,
                validation_notes=punch_record.validation_notes,
                is_holiday=punch_record.is_holiday,
                is_weekend=punch_record.is_weekend,
                is_leave=has_approved_leave,
                roster_shift_code=roster_shift_code,
                created_at=punch_record.created_at,
                updated_at=punch_record.updated_at,
            )
        else:
            # No punch record - determine status from roster/leave only
            # Priority: WO/PH/GH takes precedence over leave (can't take leave on non-working days)
            if roster_shift_code == "PH":
                attendance_status = "PUBLIC_HOLIDAY"
            elif roster_shift_code == "GH":
                attendance_status = "GENERAL_HOLIDAY"
            elif roster_shift_code == "WO":
                attendance_status = "WEEK_OFF"
            elif has_approved_leave:
                attendance_status = "LEAVE"
            else:
                attendance_status = "ABSENT"

            # Create attendance record without punch data
            is_weekend = attendance_date.weekday() >= 5
            current_time = datetime.now(timezone.utc)

            # Use roster entry ID if available, otherwise generate a unique ID from date
            from uuid import uuid5, NAMESPACE_DNS
            record_id = roster_entry.id if roster_entry else uuid5(NAMESPACE_DNS, f"{current_user.id}:{attendance_date}")

            attendance_record = AttendanceRecordResponse(
                id=record_id,
                employee_id=current_user.id,
                attendance_date=attendance_date,
                first_punch_in=None,
                last_punch_out=None,
                total_hours_worked=None,
                regular_hours=None,
                overtime_hours=None,
                break_time_taken=None,
                attendance_status=attendance_status,
                punch_status=None,
                validation_notes=None,
                is_holiday=False,
                is_weekend=is_weekend,
                is_leave=has_approved_leave,
                roster_shift_code=roster_shift_code,
                created_at=current_time,
                updated_at=current_time,
            )

        attendance_records.append(attendance_record)

    # Calculate summary statistics
    total_pages = (total_count + query.page_size - 1) // query.page_size

    # Count work days with new status logic (PRESENT + HALF_DAY count as work days)
    work_statuses = ["PRESENT", "HALF_DAY"]
    total_work_days = len([r for r in attendance_records if r.attendance_status in work_statuses])

    total_hours_worked = sum(r.total_hours_worked or Decimal("0") for r in attendance_records)
    average_hours_per_day = total_hours_worked / max(total_work_days, 1)

    # TODO: Replace hardcoded thresholds with shift-based timing from roster
    # late_days = len(
    #     [
    #         r
    #         for r in attendance_records
    #         if r.first_punch_in and r.first_punch_in.time() > time(9, 30)
    #     ]
    # )  # Hardcoded 9:30 AM threshold - should use shift start time from roster

    # early_out_days = len(
    #     [
    #         r
    #         for r in attendance_records
    #         if r.last_punch_out and r.last_punch_out.time() < time(17, 30)
    #     ]
    # )  # Hardcoded 5:30 PM threshold - should use shift end time from roster

    # Temporarily set to 0 until shift-based calculation is implemented
    late_days = 0
    early_out_days = 0

    return AttendanceHistoryResponse(
        records=attendance_records,
        total_count=total_count,
        page=query.page,
        page_size=query.page_size,
        total_pages=total_pages,
        total_work_days=total_work_days,
        total_hours_worked=total_hours_worked,
        average_hours_per_day=average_hours_per_day,
        late_days=late_days,
        early_out_days=early_out_days,
    )


@router.get("/today", response_model=PunchRecordResponse | None)
async def get_today_punch(
    request: Request,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get current shift's punch record for the authenticated employee"""

    current_time = datetime.now(timezone.utc)

    # Get shift-aware date for current time
    # Don't fetch timezone from DB to avoid async session issues - use UTC fallback
    try:
        shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
            current_user.id, current_time, session
        )
    except Exception as e:
        # # print(f"⚠️ Error in shift date calculation: {e}, using current date as fallback")
        shift_date = current_time.date()
        shift = None
        shift_mapping_id = None

    # print(f"🐛 TODAY DEBUG - Employee: {current_user.employee_id}")
    # print(f"🐛 Current time: {current_time}")
    # print(f"🐛 Calculated shift date: {shift_date}")

    punch_record = await get_punch_record_for_shift_date(current_user.id, shift_date, session)

    if not punch_record:
        return None

    return await create_punch_record_response(punch_record, session)


@router.get("/shift-info", response_model=dict)
async def get_detailed_shift_info(
    request: Request,
    target_date: date = Query(
        None,
        description="Target date for shift info (YYYY-MM-DD). If not provided, uses current date in client timezone.",
    ),
    client_timezone: str = Query(None, alias="timezone", description="Client timezone (e.g., Asia/Kolkata)"),
    local_time: datetime = Query(None, description="Client local time for accurate rollover calculation"),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get detailed shift information with timezone-aware calculations for global deployment"""

    # Validate and process client timezone for global deployment
    validated_timezone = TimezoneService.process_client_timezone(
        client_timezone, current_user.employee_id
    )

    # Get employee's timezone as fallback
    employee_timezone = await TimezoneService.get_employee_timezone(current_user.id, session)
    effective_timezone = validated_timezone or employee_timezone or "UTC"

    # Determine reference time for calculations
    if local_time and validated_timezone:
        # Use client-provided local time (most accurate for global users)
        try:
            # Convert client local time to UTC for internal processing
            import pytz
            local_tz = pytz.timezone(effective_timezone)
            if local_time.tzinfo is None:
                # Treat as naive local time and localize it
                localized_time = local_tz.localize(local_time)
            else:
                # Already timezone-aware, convert to the target timezone
                localized_time = local_time.astimezone(local_tz)
            reference_time = localized_time.astimezone(timezone.utc)
            # # print(f"🌍 Using client-provided local time: {local_time} in {effective_timezone} -> UTC: {reference_time}")
        except Exception as e:
            # # print(f"⚠️ Invalid client local time: {e}, falling back to server time")
            reference_time = datetime.now(timezone.utc)
    else:
        # Use server UTC time
        reference_time = datetime.now(timezone.utc)

    # Handle target_date logic properly
    if target_date:
        # Query specific date - use build_shift_info directly for historical/future dates
        # # print(f"🎯 Querying specific target date: {target_date}")
        shift_info = await build_shift_info(current_user.id, target_date, session)

        if not shift_info:
            return {
                "message": f"No schedule assigned for {target_date}. Please check with HR for roster assignment.",
                "has_shift": False,
                "source": "none",
                "target_date": target_date.isoformat(),
                "timezone_info": {
                    "effective_timezone": effective_timezone,
                    "timezone_name": effective_timezone,
                    "client_timezone": validated_timezone,
                    "employee_timezone": str(employee_timezone),
                },
                "calculated_shift_date": target_date.isoformat(),
                "debug_info": {
                    "query_type": "target_date_query",
                    "target_date": target_date.isoformat(),
                    "effective_timezone": effective_timezone,
                }
            }

        # Convert shift_info to the expected response format for target_date queries
        validation_info = {
            "shift_id": str(shift_info.shift_id) if shift_info.shift_id else None,
            "shift_name": shift_info.shift_name,
            "shift_code": shift_info.shift_code,
            "has_time_restrictions": shift_info.shift_code not in ["General", "WO"],
            "grace_period_applied": False,
            "message": f"{shift_info.shift_name} shift" + (" allows punching at any time" if shift_info.shift_code in ["General", "WO"] else ""),
            "source": "roster",
            "shift_mapping_id": None,
            "target_date": target_date.isoformat(),
            "calculated_shift_date": target_date.isoformat(),
            "timezone_info": {
                "effective_timezone": effective_timezone,
                "timezone_name": effective_timezone,
                "client_timezone": validated_timezone,
                "employee_timezone": str(employee_timezone),
            },
            "current_time_data": {
                "utc": reference_time.isoformat(),
                "local": TimezoneService.convert_utc_to_employee_timezone(reference_time, TimezoneService.get_timezone_by_name(effective_timezone)).isoformat(),
                "local_display": TimezoneService.convert_utc_to_employee_timezone(reference_time, TimezoneService.get_timezone_by_name(effective_timezone)).strftime("%Y-%m-%d %H:%M:%S %Z"),
            },
            "debug_info": {
                "query_type": "target_date_query",
                "target_date": target_date.isoformat(),
                "effective_timezone": effective_timezone,
                "shift_found": True,
                "is_week_off": shift_info.is_week_off,
            }
        }

        return validation_info
    else:
        # Use current time with rollover logic for "current shift" determination
        # # print(f"🕐 Calculating current shift using rollover logic")
        shift_date, shift, shift_mapping_id = await ShiftDateService.get_shift_date_for_employee(
            current_user.id, reference_time, session, effective_timezone
        )

    # Calculate timezone-aware shift date using effective timezone
    effective_tz_obj = TimezoneService.get_timezone_by_name(effective_timezone)
    employee_local_time = TimezoneService.convert_utc_to_employee_timezone(reference_time, effective_tz_obj)
    timezone_aware_shift_date = TimezoneService.calculate_timezone_aware_shift_date(
        reference_time, effective_tz_obj, is_night_shift=shift.is_overnight if shift else False
    )

    # Holiday Override Logic for Shift Info
    # Check if the calculated shift_date is a holiday
    is_h, h_name, holiday_obj = await is_week_off_or_holiday(current_user.id, shift_date, session)
    if is_h and h_name and h_name.startswith("Holiday"):
        actual_name = h_name.replace("Holiday: ", "") if "Holiday: " in h_name else h_name
        
        # Use the holiday object returned by is_week_off_or_holiday
        h_type_code = "GH"
        if holiday_obj:
            if hasattr(holiday_obj.type, "name"):
                h_type_code = holiday_obj.type.name
            else:
                h_type_code = str(holiday_obj.type).split('.')[-1]

        return {
            "shift_id": None,
            "shift_name": actual_name,
            "shift_code": h_type_code,
            "original_start_time": "00:00",
            "original_end_time": "23:59",
            "has_time_restrictions": False,
            "grace_period_applied": False,
            "is_non_working_day": True,
            "is_holiday": True,
            "holiday_name": actual_name,
            "message": f"Today is {actual_name}. Comp-off credits: ≥ 4h = 0.5, ≥ 8h = 1.0.",
            "source": "holiday",
            "target_date": target_date.isoformat() if target_date else None,
            "calculated_shift_date": shift_date.isoformat(),
            "timezone_aware_shift_date": timezone_aware_shift_date.isoformat(),
            "timezone_info": {
                "effective_timezone": effective_timezone,
                "timezone_name": effective_timezone,
                "client_timezone": validated_timezone,
                "employee_timezone": str(employee_timezone),
            },
            "debug_info": {
                "query_type": "holiday_override",
                "holiday_name": actual_name,
                "holiday_type": h_type_code
            }
        }

    # Calculate timezone-aware shift date using effective timezone
    effective_tz_obj = TimezoneService.get_timezone_by_name(effective_timezone)
    employee_local_time = TimezoneService.convert_utc_to_employee_timezone(reference_time, effective_tz_obj)
    timezone_aware_shift_date = TimezoneService.calculate_timezone_aware_shift_date(
        reference_time, effective_tz_obj, is_night_shift=shift.is_overnight if shift else False
    )

    # Debug information with enhanced timezone context
    debug_info = ShiftDateService.explain_shift_date_calculation(reference_time, shift)
    debug_info.update(
        {
            "effective_timezone": effective_timezone,
            "client_timezone": validated_timezone,
            "employee_timezone": str(employee_timezone),
            "employee_local_time": employee_local_time.isoformat(),
            "timezone_aware_shift_date": timezone_aware_shift_date.isoformat(),
            "utc_offset": TimezoneService.get_utc_offset_string(effective_tz_obj),
            "reference_time_source": "client_local_time" if (local_time and validated_timezone) else "server_utc",
        }
    )

    # print(f"🐛 SHIFT-INFO DEBUG - Employee: {current_user.employee_id}")
    # print(f"🐛 Target date parameter: {target_date}")
    # print(f"🐛 Reference time UTC: {reference_time}")
    # print(f"🐛 Effective timezone: {effective_timezone}")
    # print(f"🐛 Employee local time: {employee_local_time}")
    # print(f"🐛 Calculated shift date: {shift_date}")
    # print(f"🐛 Timezone-aware shift date: {timezone_aware_shift_date}")

    if not shift:
        return {
            "message": f"No schedule assigned for {shift_date}. Please check with HR for roster assignment.",
            "has_shift": False,
            "source": "none",
            "target_date": target_date.isoformat() if target_date else None,
            "timezone_info": {
                "effective_timezone": effective_timezone,
                "timezone_name": effective_timezone,
                "client_timezone": validated_timezone,
                "employee_timezone": str(employee_timezone),
                "utc_offset": TimezoneService.get_utc_offset_string(effective_tz_obj),
                "current_time_utc": reference_time.isoformat(),
                "current_time_local": employee_local_time.isoformat(),
                "local_display": employee_local_time.strftime("%Y-%m-%d %H:%M:%S %Z"),
            },
            "calculated_shift_date": shift_date.isoformat(),
            "timezone_aware_shift_date": timezone_aware_shift_date.isoformat(),
            "debug_info": debug_info,
        }

    # Get detailed validation info for mapped shift
    validation_info = ShiftValidationService.get_shift_info_with_grace_periods(shift)

    # Add timezone-aware response structure using effective timezone
    timezone_response = TimezoneService.create_timezone_aware_response(
        {
            "current_time": reference_time,
        },
        effective_tz_obj,
    )

    validation_info.update(
        {
            "source": "roster",  # Since ShiftDateService now only uses roster
            "shift_mapping_id": str(shift_mapping_id) if shift_mapping_id else None,
            "target_date": target_date.isoformat() if target_date else None,
            "calculated_shift_date": shift_date.isoformat(),
            "timezone_aware_shift_date": timezone_aware_shift_date.isoformat(),
            "timezone_info": {
                "effective_timezone": effective_timezone,
                "timezone_name": effective_timezone,
                "client_timezone": validated_timezone,
                "employee_timezone": str(employee_timezone),
                "utc_offset": TimezoneService.get_utc_offset_string(effective_tz_obj),
            },
            "current_time_data": {
                "utc": reference_time.isoformat(),
                "local": employee_local_time.isoformat(),
                "local_display": employee_local_time.strftime("%Y-%m-%d %H:%M:%S %Z"),
            },
            "debug_info": debug_info,
        }
    )

    return validation_info


@router.get("/timing-config", response_model=dict)
async def get_punch_timing_configuration(
    request: Request,
    current_user: Employee = Depends(get_current_user),
):
    """Get current punch timing enforcement configuration"""

    # Only HR/Admin can view timing configuration
    if not (current_user.is_hr or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR and Admin can view timing configuration",
        )

    settings = get_settings()

    return {
        "enforce_shift_timing": settings.enforce_shift_timing,
        "enforcement_status": "STRICT" if settings.enforce_shift_timing else "LENIENT",
        "description": {
            "STRICT": "Punch timing violations will block punch attempts",
            "LENIENT": "Punch timing violations will show warnings but allow punches (recommended for new system setup)",
        },
        "grace_period_minutes": settings.punch_timing_grace_period_minutes,
        "rollover_times": {"regular_shift": "00:00 (Midnight)", "night_shift": "12:00 (Noon)"},
        "configuration_note": "Set ENFORCE_SHIFT_TIMING=true in .env file to enable strict enforcement",
    }


@router.get("/timezone-info", response_model=dict)
async def get_employee_timezone_info(
    request: Request,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get employee's timezone information and current time in their timezone"""

    # Get employee's timezone
    employee_timezone = await TimezoneService.get_employee_timezone(current_user.id, session)
    current_utc = datetime.now(timezone.utc)
    current_local = TimezoneService.convert_utc_to_employee_timezone(current_utc, employee_timezone)

    return {
        "employee_id": current_user.employee_id,
        "timezone_info": {
            "timezone": str(employee_timezone),
            "timezone_name": employee_timezone.zone,
            "utc_offset": TimezoneService.get_utc_offset_string(employee_timezone),
            "is_dst": current_local.dst().total_seconds() != 0 if current_local.dst() else False,
        },
        "current_time": {
            "utc": current_utc.isoformat(),
            "local": current_local.isoformat(),
            "display": current_local.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "date_local": current_local.date().isoformat(),
            "time_local": current_local.time().strftime("%H:%M:%S"),
        },
        "available_timezones": TimezoneService.get_common_timezones(),
        "timezone_source": (
            "employee"
            if hasattr(current_user, "timezone") and current_user.timezone
            else "location"
        ),
    }


@router.post("/set-timezone")
async def set_employee_timezone(
    request: Request,
    timezone_name: str,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Set employee's personal timezone preference"""

    # Validate timezone
    if not TimezoneService.validate_timezone(timezone_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid timezone: {timezone_name}. Use /api/v1/punch/timezone-info to see available timezones.",
        )

    # Update employee's timezone
    current_user.timezone = timezone_name
    await session.commit()
    await session.refresh(current_user)

    # Get updated timezone info
    employee_timezone = TimezoneService.get_timezone_by_name(timezone_name)
    current_utc = datetime.now(timezone.utc)
    current_local = TimezoneService.convert_utc_to_employee_timezone(current_utc, employee_timezone)

    return {
        "message": "Timezone updated successfully",
        "employee_id": current_user.employee_id,
        "new_timezone": {
            "timezone": timezone_name,
            "timezone_name": employee_timezone.zone,
            "utc_offset": TimezoneService.get_utc_offset_string(employee_timezone),
            "current_local_time": current_local.strftime("%Y-%m-%d %H:%M:%S %Z"),
        },
    }


@router.get("/employee/{employee_code}/date/{target_date}", response_model=EmployeeAttendanceStatusResponse)
@handle_service_errors("Get employee attendance status")
async def get_employee_attendance_status(
    employee_code: str,
    target_date: date,
    current_user: Employee = Depends(get_current_hr_manager_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """
    Get attendance status for a specific employee on a specific date

    **Access:** HR Manager only (requires both is_hr and is_manager to be True)

    **Parameters:**
    - employee_code: Employee ID (e.g., IEIPL2708)
    - target_date: Date in YYYY-MM-DD format

    **Returns:**
    - Employee details, shift information, punch records, and attendance status
    """

    # Validate employee code format
    validate.validate_required_field(employee_code, "Employee code")
    validate.validate_employee_id_format(employee_code)

    # Get employee by employee_id (case-insensitive)
    employee_query = select(Employee).where(func.upper(Employee.employee_id) == employee_code.upper())
    employee_result = await session.execute(employee_query)
    employee = employee_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with code {employee_code} not found"
        )

    # Get shift information for the target date
    shift_info = await build_shift_info(employee.id, target_date, session)

    # Get punch record for the target date (use calendar date, not shift date)
    punch_record = await get_punch_record_for_calendar_date(employee.id, target_date, session)

    # Get roster entry for the target date
    roster_query = select(RosterEntry).where(
        and_(
            RosterEntry.employee_id == employee.id,
            RosterEntry.roster_date == target_date,
        )
    )
    roster_result = await session.execute(roster_query)
    roster_entry = roster_result.scalar_one_or_none()
    roster_shift_code = roster_entry.shift_code if roster_entry else None

    # Check for approved leave on the target date
    leave_query = select(LeaveApplication).where(
        and_(
            LeaveApplication.employee_id == employee.id,
            LeaveApplication.status == LeaveStatus.APPROVED,
            LeaveApplication.start_date <= target_date,
            LeaveApplication.end_date >= target_date,
        )
    )
    leave_result = await session.execute(leave_query)
    has_approved_leave = leave_result.scalar_one_or_none() is not None

    # Calculate attendance status based on punch record, roster, and leave
    attendance_status = None
    if punch_record:
        attendance_status = calculate_attendance_status(
            punch_record, roster_shift_code=roster_shift_code, has_approved_leave=has_approved_leave
        )
    else:
        attendance_status = "ABSENT"

    # Create punch record response if exists
    punch_record_response = None
    if punch_record:
        punch_record_response = await create_punch_record_response(punch_record, session)

    # Simple weekend check
    is_weekend = target_date.weekday() >= 5  # Saturday=5, Sunday=6

    # Set holiday and leave flags
    is_holiday = punch_record.is_holiday if punch_record else False
    is_leave = has_approved_leave

    return EmployeeAttendanceStatusResponse(
        employee_id=employee.id,
        employee_code=employee.employee_id,
        employee_name=employee.full_name,
        attendance_date=target_date,
        shift_info=shift_info,
        punch_record=punch_record_response,
        attendance_status=attendance_status,
        total_hours_worked=punch_record.total_hours if punch_record else None,
        is_holiday=is_holiday,
        is_weekend=is_weekend,
        is_leave=is_leave,
        validation_notes=punch_record.validation_notes if punch_record else None,
    )


@router.get("/employee/{employee_code}/history", response_model=AttendanceHistoryResponse)
@handle_service_errors("Get employee attendance history")
async def get_employee_attendance_history(
    employee_code: str,
    start_date: date = Query(None, description="Start date for history (YYYY-MM-DD)"),
    end_date: date = Query(None, description="End date for history (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(30, ge=1, le=100, description="Items per page"),
    current_user: Employee = Depends(get_current_hr_manager_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """
    Get attendance history for a specific employee with date range filtering

    **Access:** HR Manager only (requires both is_hr and is_manager to be True)

    **Parameters:**
    - employee_code: Employee ID (e.g., IEIPL2708)
    - start_date: Start date (defaults to first day of current month)
    - end_date: End date (defaults to today)
    - page: Page number (default: 1)
    - page_size: Items per page (default: 30, max: 100)

    **Returns:**
    - Paginated attendance history with summary statistics
    """

    # Validate employee code format
    validate.validate_required_field(employee_code, "Employee code")
    validate.validate_employee_id_format(employee_code)

    # Get employee by employee_id (case-insensitive)
    employee_query = select(Employee).where(func.upper(Employee.employee_id) == employee_code.upper())
    employee_result = await session.execute(employee_query)
    employee = employee_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with code {employee_code} not found"
        )

    # Set default date range if not provided
    end_date_final = end_date or date.today()
    start_date_final = start_date or date(end_date_final.year, end_date_final.month, 1)

    # Validate date range
    if start_date_final > end_date_final:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be before or equal to end_date"
        )

    # Build query for punch records
    base_query = (
        select(PunchRecord)
        .where(
            and_(
                PunchRecord.employee_id == employee.id,
                PunchRecord.date >= start_date_final,
                PunchRecord.date <= end_date_final,
            )
        )
        .order_by(desc(PunchRecord.date))
    )

    # Get total count
    count_query = select(func.count(PunchRecord.punch_id)).where(
        and_(
            PunchRecord.employee_id == employee.id,
            PunchRecord.date >= start_date_final,
            PunchRecord.date <= end_date_final,
        )
    )

    total_count_result = await session.execute(count_query)
    total_count = total_count_result.scalar()

    # Apply pagination
    offset = (page - 1) * page_size
    paginated_query = base_query.offset(offset).limit(page_size)

    # Fetch punch records for the date range (convert to dict for quick lookup)
    # Load regularization_request relationship to check for CLIENT_HOLIDAY
    punch_query_all = select(PunchRecord).options(
        selectinload(PunchRecord.regularization_request)
    ).where(
        and_(
            PunchRecord.employee_id == employee.id,
            PunchRecord.date >= start_date_final,
            PunchRecord.date <= end_date_final,
        )
    )
    punch_result_all = await session.execute(punch_query_all)
    punch_records_dict = {punch.date: punch for punch in punch_result_all.scalars().all()}

    # Fetch roster entries for the date range
    roster_query = select(RosterEntry).where(
        and_(
            RosterEntry.employee_id == employee.id,
            RosterEntry.roster_date >= start_date_final,
            RosterEntry.roster_date <= end_date_final,
        )
    )
    roster_result = await session.execute(roster_query)
    roster_entries = {entry.roster_date: entry for entry in roster_result.scalars().all()}

    # Fetch approved leaves for the date range
    leave_query = select(LeaveApplication).where(
        and_(
            LeaveApplication.employee_id == employee.id,
            LeaveApplication.status == LeaveStatus.APPROVED,
            LeaveApplication.start_date <= end_date_final,
            LeaveApplication.end_date >= start_date_final,
        )
    )
    leave_result = await session.execute(leave_query)
    approved_leaves = leave_result.scalars().all()

    # Create a set of dates with approved leaves
    leave_dates = set()
    for leave_app in approved_leaves:
        curr_d = leave_app.start_date
        while curr_d <= leave_app.end_date:
            if start_date_final <= curr_d <= end_date_final:
                leave_dates.add(curr_d)
            curr_d += timedelta(days=1)

    # NEW: Fetch holidays for the date range and employee's location
    # Get employee state
    loc_id = employee.work_location_id or employee.base_location_id
    emp_state = None
    if loc_id:
        loc_res = await session.execute(select(Location.state).where(Location.id == loc_id))
        emp_state = loc_res.scalar_one_or_none()

    # Fetch holidays
    holiday_filters = [
        and_(
            Holiday.holiday_date >= start_date_final,
            Holiday.holiday_date <= end_date_final,
            Holiday.is_active == True
        )
    ]
    if emp_state:
        holiday_filters.append(
            or_(
                func.cardinality(Holiday.state) == 0,
                Holiday.state.any(emp_state),
                Holiday.state.any("All States")
            )
        )
    else:
        holiday_filters.append(func.cardinality(Holiday.state) == 0)

    holiday_query = select(Holiday).where(and_(*holiday_filters))
    holiday_result = await session.execute(holiday_query)
    holidays_dict = {h.holiday_date: h for h in holiday_result.scalars().all()}

    # Get all unique dates from BOTH roster entries AND punch records
    all_dates = set(roster_entries.keys()) | set(punch_records_dict.keys())
    all_dates = sorted(all_dates, reverse=True)

    # Update total count to reflect all dates (roster + punch)
    total_count = len(all_dates)

    # Apply pagination to dates
    paginated_dates = all_dates[offset : offset + page_size]

    # Convert to attendance records format
    attendance_records = []
    for attendance_date in paginated_dates:
        # Get roster entry and punch record for this date
        roster_entry = roster_entries.get(attendance_date)
        punch_record = punch_records_dict.get(attendance_date)
        
        # Determine shift code: Roster -> Holiday -> None
        roster_shift_code = roster_entry.shift_code if roster_entry else None
        
        # Check if it's a holiday dynamically
        holiday_obj = holidays_dict.get(attendance_date)
        if holiday_obj and (not roster_shift_code or roster_shift_code in ["GENERAL", "MORNING", "NOON", "EVENING", "NIGHT"]):
            # Use holiday category if roster is generic or missing
            roster_shift_code = holiday_obj.category.value if hasattr(holiday_obj.category, "value") else str(holiday_obj.category)

        # Check if user has approved leave for this date
        has_approved_leave = attendance_date in leave_dates

        # Calculate attendance status
        if punch_record:
            # Has punch record - use full calculation
            attendance_status = calculate_attendance_status(
                punch_record, roster_shift_code=roster_shift_code, has_approved_leave=has_approved_leave
            )

            attendance_record = AttendanceRecordResponse(
                id=punch_record.punch_id,
                employee_id=punch_record.employee_id,
                attendance_date=punch_record.date,
                first_punch_in=punch_record.punch_in,
                last_punch_out=punch_record.punch_out,
                total_hours_worked=punch_record.total_hours,
                regular_hours=punch_record.regular_hours,
                overtime_hours=punch_record.overtime_hours,
                break_time_taken=punch_record.break_time_taken,
                attendance_status=attendance_status,
                punch_status=punch_record.punch_status,
                validation_notes=punch_record.validation_notes,
                is_holiday=punch_record.is_holiday,
                is_weekend=punch_record.is_weekend,
                is_leave=has_approved_leave,
                roster_shift_code=roster_shift_code,
                created_at=punch_record.created_at,
                updated_at=punch_record.updated_at,
            )
        else:
            # No punch record - determine status from roster/leave only
            # Priority: WO/PH/GH takes precedence over leave (can't take leave on non-working days)
            if roster_shift_code == "PH":
                attendance_status = "PUBLIC_HOLIDAY"
            elif roster_shift_code == "GH":
                attendance_status = "GENERAL_HOLIDAY"
            elif roster_shift_code == "WO":
                attendance_status = "WEEK_OFF"
            elif has_approved_leave:
                attendance_status = "LEAVE"
            else:
                attendance_status = "ABSENT"

            # Create attendance record without punch data
            is_weekend = attendance_date.weekday() >= 5
            current_time = datetime.now(timezone.utc)

            # Use roster entry ID if available, otherwise generate a unique ID from date
            from uuid import uuid5, NAMESPACE_DNS
            record_id = roster_entry.id if roster_entry else uuid5(NAMESPACE_DNS, f"{employee.id}:{attendance_date}")

            attendance_record = AttendanceRecordResponse(
                id=record_id,
                employee_id=employee.id,
                attendance_date=attendance_date,
                first_punch_in=None,
                last_punch_out=None,
                total_hours_worked=None,
                regular_hours=None,
                overtime_hours=None,
                break_time_taken=None,
                attendance_status=attendance_status,
                punch_status=None,
                validation_notes=None,
                is_holiday=False,
                is_weekend=is_weekend,
                is_leave=has_approved_leave,
                roster_shift_code=roster_shift_code,
                created_at=current_time,
                updated_at=current_time,
            )

        attendance_records.append(attendance_record)

    # Calculate summary statistics
    total_pages = (total_count + page_size - 1) // page_size

    # Count work days with new status logic (PRESENT + HALF_DAY count as work days)
    work_statuses = ["PRESENT", "HALF_DAY"]
    total_work_days = len([r for r in attendance_records if r.attendance_status in work_statuses])

    total_hours_worked = sum(r.total_hours_worked or Decimal("0") for r in attendance_records)
    average_hours_per_day = total_hours_worked / max(total_work_days, 1)

    late_days = len(
        [
            r
            for r in attendance_records
            if r.first_punch_in and r.first_punch_in.time() > time(9, 30)
        ]
    )  # Assuming 9:30 AM as late threshold

    early_out_days = len(
        [
            r
            for r in attendance_records
            if r.last_punch_out and r.last_punch_out.time() < time(17, 30)
        ]
    )  # Assuming 5:30 PM as early out threshold

    return AttendanceHistoryResponse(
        records=attendance_records,
        total_count=total_count,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        total_work_days=total_work_days,
        total_hours_worked=total_hours_worked,
        average_hours_per_day=average_hours_per_day,
        late_days=late_days,
        early_out_days=early_out_days,
    )


@router.put("/employee/{employee_code}/date/{target_date}/override-times")
@handle_db_transaction(commit_transaction=True, success_message="Override request submitted successfully")
@handle_service_errors("Submit HR punch override request")
async def submit_hr_punch_override_request(
    employee_code: str,
    target_date: date,
    override_request: HrPunchOverrideRequest,
    timezone: str = Query("Asia/Kolkata", description="Client timezone"),
    current_user: Employee = Depends(get_current_hr_manager_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Submit HR punch override request (requires manager approval)

    **Access:** HR Manager only (requires both is_hr and is_manager to be True)

    **New Behavior:**
    - Creates an approval request for the employee's manager
    - Sends email and notification to the manager
    - Manager must approve/reject the override request
    - Punch times are only updated after manager approval

    **Parameters:**
    - employee_code: Employee ID (e.g., IEIPL2416)
    - target_date: Date in YYYY-MM-DD format
    - override_request: Proposed punch times and reason
    - timezone: Client timezone (default: Asia/Kolkata)

    **Approval Flow:**
    1. HR submits override request
    2. Manager receives email + notification
    3. Manager approves/rejects via approval inbox
    4. On approval: Punch times are updated
    5. On rejection: Request is declined

    **Returns:**
    - Approval request details with PENDING status
    - Approver information (employee's manager)
    """
    # Validate employee code format
    validate.validate_required_field(employee_code, "Employee code")
    validate.validate_employee_id_format(employee_code)

    # Get employee by employee_id (case-insensitive)
    employee_query = select(Employee).where(func.upper(Employee.employee_id) == employee_code.upper())
    employee_result = await session.execute(employee_query)
    employee = employee_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with code {employee_code} not found"
        )

    # Extract time components from datetime if provided
    proposed_punch_in_time = None
    proposed_punch_out_time = None

    if override_request.proposed_punch_in:
        proposed_punch_in_time = override_request.proposed_punch_in.time()

    if override_request.proposed_punch_out:
        proposed_punch_out_time = override_request.proposed_punch_out.time()

    # Initialize HR override service
    override_service = HrPunchOverrideService(session)

    # Submit override request (creates approval workflow)
    result = await override_service.submit_override_request(
        employee_id=employee.id,
        hr_user_id=current_user.id,
        target_date=target_date,
        proposed_punch_in=proposed_punch_in_time,
        proposed_punch_out=proposed_punch_out_time,
        override_reason=override_request.override_reason,
        client_timezone=timezone,
        reason_code=override_request.reason_code,
    )

    # Log audit entry
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.CREATE,
        resource_type="hr_punch_override_request",
        resource_id=str(result["approval_request_id"]),
        module=ModuleEnum.ATTENDANCE,
        request=None,
        details={
            "action": "hr_punch_override_request_submitted",
            "target_employee": employee_code,
            "target_date": target_date.isoformat(),
            "reason": override_request.override_reason,
            "status": "PENDING",
        },
    )

    # Return response (decorator will wrap it in standard API format)
    return {
        "approval_request_id": result["approval_request_id"],
        "status": result["status"],
        "employee_code": result["employee_code"],
        "employee_name": result["employee_name"],
        "target_date": result["target_date"],
        "approver_id": str(result["approver_id"]) if result.get("approver_id") else None,
        "approver_name": result.get("approver_name"),
        "message": "Override request submitted successfully. Awaiting manager approval.",
    }

    # Create notification for employee about attendance regularization
    # print(f"🔔 NOTIFICATION_DEBUG: Starting notification creation for employee {employee_code}")
    # print(f"🔔 Employee ID: {employee.id}")
    # print(f"🔔 HR Manager: {current_user.employee_id} (ID: {current_user.id})")
    # print(f"🔔 Target Date: {target_date}")
    # print(f"🔔 Reason: {update_request.reason}")

    notification_service = NotificationService(session)

    # Determine changes made for notification message
    changes_made = []
    if update_request.punch_in and (not previous_values.get("punch_in") or
                                   previous_values["punch_in"] != update_request.punch_in.isoformat()):
        changes_made.append("punch in time")
        # print(f"🔔 NOTIFICATION_DEBUG: Punch in time changed - Old: {previous_values.get('punch_in')}, New: {update_request.punch_in.isoformat()}")
    if update_request.punch_out and (not previous_values.get("punch_out") or
                                    previous_values["punch_out"] != update_request.punch_out.isoformat()):
        changes_made.append("punch out time")
        # print(f"🔔 NOTIFICATION_DEBUG: Punch out time changed - Old: {previous_values.get('punch_out')}, New: {update_request.punch_out.isoformat()}")

    changes_text = " and ".join(changes_made) if changes_made else "attendance record"
    action_type = "updated" if previous_values.get("punch_in") or previous_values.get("punch_out") else "created"

    # print(f"🔔 NOTIFICATION_DEBUG: Changes detected: {changes_made}")
    # print(f"🔔 NOTIFICATION_DEBUG: Action type: {action_type}")
    # print(f"🔔 NOTIFICATION_DEBUG: Changes text: {changes_text}")

    # Create notification message
    notification_title = f"Attendance Record {action_type.title()}"
    notification_message = (
        f"Your {changes_text} for {target_date.strftime('%B %d, %Y')} has been {action_type} by HR. "
        f"Reason: {update_request.reason}"
    )

    # print(f"🔔 NOTIFICATION_DEBUG: Notification title: {notification_title}")
    # print(f"🔔 NOTIFICATION_DEBUG: Notification message: {notification_message}")

    # Prepare notification metadata for debugging
    notification_metadata = {
        "hr_override": True,
        "employee_code": employee_code,
        "target_date": target_date.isoformat(),
        "reason": update_request.reason,
        "changes_made": changes_made,
        "action_type": action_type,
        "hr_manager": current_user.employee_id,
        "previous_values": previous_values,
        "new_values": {
            "punch_in": update_request.punch_in.isoformat() if update_request.punch_in else None,
            "punch_out": update_request.punch_out.isoformat() if update_request.punch_out else None,
        },
    }

    notification_tags = [
        "attendance",
        "hr_override",
        "regularization",
        f"employee_{employee_code}",
        action_type
    ]

    # print(f"🔔 NOTIFICATION_DEBUG: Metadata prepared: {notification_metadata}")
    # print(f"🔔 NOTIFICATION_DEBUG: Tags: {notification_tags}")

    try:
        # print(f"🔔 NOTIFICATION_DEBUG: Attempting to create notification...")

        notification = await notification_service.create_notification(
            recipient_id=employee.id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.ATTENDANCE_REGULARIZATION,
            title=notification_title,
            message=notification_message,
            priority=NotificationPriority.NORMAL,
            action_text="View Attendance",
            action_url=f"/employee/attendance/history?date={target_date}",
            reference_type="punch_record",
            reference_id=punch_record.punch_id,
            sender_id=current_user.id,
            notification_metadata=notification_metadata,
            tags=notification_tags,
        )

        # print(f"🔔 ✅ NOTIFICATION_SUCCESS: Notification created successfully!")
        # print(f"🔔 Notification ID: {notification.id}")
        # print(f"🔔 Recipient: {employee_code} (ID: {employee.id})")
        # print(f"🔔 Title: {notification_title}")
        # print(f"🔔 Type: {NotificationType.READ}")
        # print(f"🔔 Category: {NotificationCategory.ATTENDANCE_REGULARIZATION}")
        # print(f"🔔 Priority: {NotificationPriority.NORMAL}")
        pass

    except Exception as e:
        # print(f"🔔 ❌ NOTIFICATION_ERROR: Failed to create notification for employee {employee_code}")
        # print(f"🔔 Error type: {type(e).__name__}")
        # print(f"🔔 Error message: {str(e)}")
        # print(f"🔔 Employee ID: {employee.id}")
        # print(f"🔔 HR Manager ID: {current_user.id}")
        # print(f"🔔 Punch Record ID: {punch_record.punch_id}")
        # print(f"🔔 Target Date: {target_date}")

        # # Additional debugging for specific error types
        # if "recipient_id" in str(e).lower():
        #     print(f"🔔 DEBUG: Recipient ID validation issue - Employee ID: {employee.id}, Type: {type(employee.id)}")
        # if "reference_id" in str(e).lower():
        #     print(f"🔔 DEBUG: Reference ID validation issue - Punch Record ID: {punch_record.punch_id}, Type: {type(punch_record.punch_id)}")
        # if "sender_id" in str(e).lower():
        #     print(f"🔔 DEBUG: Sender ID validation issue - HR Manager ID: {current_user.id}, Type: {type(current_user.id)}")

        # Print full traceback for debugging
        import traceback
        # print(f"🔔 FULL_TRACEBACK:")
        # traceback.print_exc()

        # Don't fail the main operation if notification fails
        # print(f"🔔 NOTIFICATION_DEBUG: Continuing with main operation despite notification failure")
        pass

    return UpdatePunchTimesResponse(
        success=True,
        message="Punch times updated successfully",
        updated_punch_record=updated_punch_record_response,
        previous_values=previous_values,
        audit_details=audit_details,
    )


@router.post("/hr-direct-override/{employee_code}", response_model=HrPunchOverrideApprovalResponse)
async def hr_direct_override(
    employee_code: str,
    request: HrPunchOverrideRequest,
    target_date: date = Query(..., description="Date to regularize"),
    current_user: Employee = Depends(get_current_hr_manager_user),
    session: AsyncSession = Depends(get_async_session),
    timezone: str = Query("Asia/Kolkata", description="Client timezone"),
):
    """
    Directly regularize an employee's attendance by HR Manager.
    Bypasses manager approval workflow.
    
    Inputs match the existing override endpoint for consistency.
    """
    service = HrPunchOverrideService(session)

    # Lookup employee by code to match existing behavior
    employee_query = select(Employee).where(func.upper(Employee.employee_id) == employee_code.upper())
    employee_result = await session.execute(employee_query)
    employee = employee_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with code {employee_code} not found"
        )

    try:
        # Extract time components from request
        proposed_punch_in_time = None
        if request.proposed_punch_in:
            proposed_punch_in_time = request.proposed_punch_in.time()

        proposed_punch_out_time = None
        if request.proposed_punch_out:
            proposed_punch_out_time = request.proposed_punch_out.time()

        result = await service.apply_direct_override(
            employee_id=employee.id,
            hr_user_id=current_user.id,
            target_date=target_date,
            proposed_punch_in=proposed_punch_in_time,
            proposed_punch_out=proposed_punch_out_time,
            override_reason=request.override_reason,
            client_timezone=timezone,
            reason_code=request.reason_code,
        )

        return HrPunchOverrideApprovalResponse(
            success=True,
            message=result["message"],
            approval_request_id=result["approval_request_id"],
            status="APPROVED",
            employee_code=result["employee_code"],
            target_date=result["date"],
            decision_reason="Direct Regularization",
            punch_record_id=UUID(result["punch_record_id"]),
        )
    except Exception as e:
        # Handle specific service errors if needed, or stick to generic 400
        raise HTTPException(status_code=400, detail=str(e))

