"""Punch in/out endpoints with geo-tagging and geo-fencing"""

from datetime import datetime, date, timezone, time
from typing import Optional, List
from decimal import Decimal
import ipaddress

from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc, func, extract
from uuid import UUID

from src.db.database import get_async_session
from src.api.v1.dependencies.auth import get_current_user
from src.models.employee import Employee
from src.models.punch import PunchRecord, AttendanceRecord
from src.models.shift import EmployeeShiftMapping, Shift
from src.models.location import Location
from src.schemas.punch_schemas import (
    PunchInRequest, PunchOutRequest, PunchRecordResponse, PunchStatusResponse,
    AttendanceRecordResponse, AttendanceHistoryQuery, AttendanceHistoryResponse,
    PunchValidationResponse, ErrorResponse
)

router = APIRouter(prefix="/punch", tags=["Punch Management"])


async def get_employee_current_shift(
    employee_id: UUID, 
    target_date: date,
    session: AsyncSession
) -> Optional[tuple[EmployeeShiftMapping, Shift]]:
    """Get employee's current shift mapping and shift details"""
    
    query = select(EmployeeShiftMapping, Shift).join(
        Shift, EmployeeShiftMapping.shift_id == Shift.id
    ).where(
        and_(
            EmployeeShiftMapping.employee_id == employee_id,
            EmployeeShiftMapping.is_active == True,
            EmployeeShiftMapping.effective_from <= target_date,
            (EmployeeShiftMapping.effective_to.is_(None)) | 
            (EmployeeShiftMapping.effective_to >= target_date)
        )
    ).order_by(desc(EmployeeShiftMapping.effective_from))
    
    result = await session.execute(query)
    shift_data = result.first()
    
    return shift_data if shift_data else None


async def get_employee_work_location(
    employee_id: UUID,
    session: AsyncSession
) -> Optional[Location]:
    """Get employee's work location for geo-fencing"""
    
    query = select(Location).join(
        Employee, Employee.base_location_id == Location.id
    ).where(Employee.id == employee_id)
    
    result = await session.execute(query)
    return result.scalar_one_or_none()


async def get_today_punch_record(
    employee_id: UUID,
    target_date: date,
    session: AsyncSession
) -> Optional[PunchRecord]:
    """Get today's punch record for the employee"""
    
    query = select(PunchRecord).where(
        and_(
            PunchRecord.employee_id == employee_id,
            PunchRecord.date == target_date
        )
    ).order_by(desc(PunchRecord.created_at))
    
    result = await session.execute(query)
    return result.first()


def validate_punch_location(
    punch_lat: float,
    punch_long: float,
    office_lat: float,
    office_long: float,
    allowed_radius: float = 100.0
) -> tuple[bool, float]:
    """Validate punch location against office location using Haversine formula"""
    
    import math
    
    # Convert to radians
    lat1, lon1, lat2, lon2 = map(math.radians, [punch_lat, punch_long, office_lat, office_long])
    
    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    distance = 6371000 * c  # Earth radius in meters
    
    is_valid = distance <= allowed_radius
    return is_valid, distance


@router.get("/status", response_model=PunchStatusResponse)
async def get_punch_status(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get current punch status for the authenticated employee"""
    
    today = date.today()
    
    # Get today's punch record
    punch_record = await get_today_punch_record(current_user.id, today, session)
    
    # Get employee's shift information
    shift_data = await get_employee_current_shift(current_user.id, today, session)
    
    # Get work location
    work_location = await get_employee_work_location(current_user.id, session)
    
    # Calculate today's total hours
    today_total_hours = None
    if punch_record and punch_record.total_hours:
        today_total_hours = punch_record.total_hours
    
    # Prepare response
    response = PunchStatusResponse(
        is_punched_in=punch_record is not None and punch_record.punch_in is not None and punch_record.punch_out is None,
        current_punch_record=PunchRecordResponse.from_orm(punch_record) if punch_record else None,
        today_total_hours=today_total_hours,
        shift_start_time=shift_data[1].start_time.strftime("%H:%M") if shift_data else None,
        shift_end_time=shift_data[1].calculated_end_time.strftime("%H:%M") if shift_data else None,
        expected_location={
            "lat": float(work_location.latitude),
            "long": float(work_location.longitude)
        } if work_location and work_location.latitude and work_location.longitude else None,
        geo_fence_radius=100.0  # Default radius, can be made configurable
    )
    
    return response


@router.post("/validate-location", response_model=PunchValidationResponse)
async def validate_punch_location_endpoint(
    request: PunchInRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session)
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
            shift_message="Cannot validate without work location"
        )
    
    # Validate location
    is_location_valid, distance = validate_punch_location(
        request.location.lat,
        request.location.long,
        float(work_location.latitude),
        float(work_location.longitude),
        100.0  # Default radius
    )
    
    # Get shift information for timing validation
    today = date.today()
    shift_data = await get_employee_current_shift(current_user.id, today, session)
    
    shift_timing_valid = True
    shift_message = "Within shift timing"
    
    if shift_data:
        shift = shift_data[1]
        current_time = datetime.now().time()
        
        # Simple shift timing validation (can be enhanced)
        shift_start = shift.start_time
        shift_end = shift.calculated_end_time
        
        # Allow 30 minutes before and after shift
        early_allowed = (datetime.combine(date.today(), shift_start) - 
                        timedelta(minutes=30)).time()
        late_allowed = (datetime.combine(date.today(), shift_end) + 
                       timedelta(minutes=30)).time()
        
        if not (early_allowed <= current_time <= late_allowed):
            shift_timing_valid = False
            shift_message = f"Outside shift timing. Shift: {shift_start}-{shift_end}"
    
    return PunchValidationResponse(
        is_valid=is_location_valid and shift_timing_valid,
        validation_message="Valid punch location and timing" if is_location_valid and shift_timing_valid else "Invalid punch",
        distance_from_office=distance,
        allowed_radius=100.0,
        shift_timing_valid=shift_timing_valid,
        shift_message=shift_message
    )


@router.post("/in", response_model=PunchRecordResponse)
async def punch_in(
    request: PunchInRequest,
    http_request: Request,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Punch in with geo-location validation"""
    
    today = date.today()
    now = datetime.now(timezone.utc)
    
    # Check if already punched in today
    existing_punch = await get_today_punch_record(current_user.id, today, session)
    if existing_punch and existing_punch.punch_in and not existing_punch.punch_out:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already punched in today. Please punch out first."
        )
    
    # Get employee's shift and work location
    shift_data = await get_employee_current_shift(current_user.id, today, session)
    work_location = await get_employee_work_location(current_user.id, session)
    
    # Get client IP
    client_ip = http_request.client.host if http_request.client else None
    
    # Create new punch record or update existing one
    if existing_punch and existing_punch.punch_out:
        # Employee punched out earlier, create new record for second punch in
        punch_record = PunchRecord(
            employee_id=current_user.id,
            date=today,
            punch_in=now,
            lat=Decimal(str(request.location.lat)),
            long=Decimal(str(request.location.long)),
            device_type=request.device.device_type,
            device_info=request.device.device_info,
            remote_ip=client_ip,
            created_by_id=current_user.id
        )
    else:
        # First punch in of the day
        punch_record = existing_punch if existing_punch else PunchRecord(
            employee_id=current_user.id,
            date=today,
            created_by_id=current_user.id
        )
        
        punch_record.punch_in = now
        punch_record.lat = Decimal(str(request.location.lat))
        punch_record.long = Decimal(str(request.location.long))
        punch_record.device_type = request.device.device_type
        punch_record.device_info = request.device.device_info
        punch_record.remote_ip = client_ip
    
    # Set shift mapping
    if shift_data:
        punch_record.shift_mapping_id = shift_data[0].id
    
    # Set expected location and validate
    if work_location and work_location.latitude and work_location.longitude:
        punch_record.expected_lat = work_location.latitude
        punch_record.expected_long = work_location.longitude
        punch_record.work_location_id = work_location.id
        
        # Validate geo-location
        punch_record.validate_geo_location(100.0)  # 100m radius
    else:
        punch_record.location_validation_status = "NO_LOCATION"
        punch_record.validation_notes = "Work location not configured"
    
    # Add audit log entry
    punch_record.update_audit_log("PUNCH_IN", {
        "location": {"lat": float(request.location.lat), "long": float(request.location.long)},
        "device": request.device.dict(),
        "notes": request.notes,
        "validation_status": punch_record.location_validation_status
    }, current_user.id)
    
    # Save to database
    if not existing_punch:
        session.add(punch_record)
    
    await session.commit()
    await session.refresh(punch_record)
    
    return PunchRecordResponse.from_orm(punch_record)


@router.post("/out", response_model=PunchRecordResponse)
async def punch_out(
    request: PunchOutRequest,
    http_request: Request,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Punch out with work hours calculation"""
    
    today = date.today()
    now = datetime.now(timezone.utc)
    
    # Get today's punch record
    punch_record = await get_today_punch_record(current_user.id, today, session)
    
    if not punch_record or not punch_record.punch_in:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No punch in record found for today. Please punch in first."
        )
    
    if punch_record.punch_out:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already punched out for today."
        )
    
    # Update punch out details
    punch_record.punch_out = now
    punch_record.break_time_taken = Decimal(str(request.break_time_taken)) if request.break_time_taken else None
    
    # Update location if provided
    if request.location:
        punch_record.lat = Decimal(str(request.location.lat))
        punch_record.long = Decimal(str(request.location.long))
        
        # Re-validate location for punch out
        if punch_record.expected_lat and punch_record.expected_long:
            punch_record.validate_geo_location(100.0)
    
    # Calculate total hours
    punch_record.calculate_total_hours()
    
    # Get shift information for overtime calculation
    shift_data = await get_employee_current_shift(current_user.id, today, session)
    if shift_data:
        shift = shift_data[1]
        shift_hours = shift.total_work_hours
        
        if punch_record.total_hours and punch_record.total_hours > shift_hours:
            punch_record.overtime_hours = punch_record.total_hours - Decimal(str(shift_hours))
            punch_record.regular_hours = Decimal(str(shift_hours))
        else:
            punch_record.regular_hours = punch_record.total_hours
            punch_record.overtime_hours = Decimal('0.00')
    
    # Add audit log entry
    punch_record.update_audit_log("PUNCH_OUT", {
        "location": {"lat": float(request.location.lat), "long": float(request.location.long)} if request.location else None,
        "device": request.device.dict(),
        "break_time_taken": float(request.break_time_taken) if request.break_time_taken else None,
        "total_hours": float(punch_record.total_hours) if punch_record.total_hours else None,
        "notes": request.notes
    }, current_user.id)
    
    await session.commit()
    await session.refresh(punch_record)
    
    return PunchRecordResponse.from_orm(punch_record)


@router.get("/history", response_model=AttendanceHistoryResponse)
async def get_attendance_history(
    query: AttendanceHistoryQuery = Depends(),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get attendance history for the authenticated employee"""
    
    # Set default date range if not provided
    end_date = query.end_date or date.today()
    start_date = query.start_date or date(end_date.year, end_date.month, 1)
    
    # Build query for punch records
    base_query = select(PunchRecord).where(
        and_(
            PunchRecord.employee_id == current_user.id,
            PunchRecord.date >= start_date,
            PunchRecord.date <= end_date
        )
    ).order_by(desc(PunchRecord.date))
    
    # Get total count
    count_query = select(func.count(PunchRecord.punch_id)).where(
        and_(
            PunchRecord.employee_id == current_user.id,
            PunchRecord.date >= start_date,
            PunchRecord.date <= end_date
        )
    )
    
    total_count_result = await session.execute(count_query)
    total_count = total_count_result.scalar()
    
    # Apply pagination
    offset = (query.page - 1) * query.page_size
    paginated_query = base_query.offset(offset).limit(query.page_size)
    
    result = await session.execute(paginated_query)
    punch_records = result.scalars().all()
    
    # Convert to attendance records format
    attendance_records = []
    for punch in punch_records:
        attendance_record = AttendanceRecordResponse(
            id=punch.punch_id,  # Using punch_id as attendance record id
            employee_id=punch.employee_id,
            attendance_date=punch.date,
            first_punch_in=punch.punch_in,
            last_punch_out=punch.punch_out,
            total_hours_worked=punch.total_hours,
            regular_hours=punch.regular_hours,
            overtime_hours=punch.overtime_hours,
            break_time_taken=punch.break_time_taken,
            attendance_status="PRESENT" if punch.punch_in else "ABSENT",
            is_holiday=punch.is_holiday,
            is_weekend=punch.is_weekend,
            is_leave=False,  # This would come from leave records
            created_at=punch.created_at,
            updated_at=punch.updated_at
        )
        attendance_records.append(attendance_record)
    
    # Calculate summary statistics
    total_pages = (total_count + query.page_size - 1) // query.page_size
    total_work_days = len([r for r in attendance_records if r.attendance_status == "PRESENT"])
    total_hours_worked = sum(r.total_hours_worked or Decimal('0') for r in attendance_records)
    average_hours_per_day = total_hours_worked / max(total_work_days, 1)
    late_days = len([r for r in attendance_records if r.first_punch_in and 
                    r.first_punch_in.time() > time(9, 30)])  # Assuming 9:30 AM as late threshold
    early_out_days = len([r for r in attendance_records if r.last_punch_out and 
                         r.last_punch_out.time() < time(17, 30)])  # Assuming 5:30 PM as early out threshold
    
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
        early_out_days=early_out_days
    )


@router.get("/today", response_model=Optional[PunchRecordResponse])
async def get_today_punch(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get today's punch record for the authenticated employee"""
    
    today = date.today()
    punch_record = await get_today_punch_record(current_user.id, today, session)
    
    if not punch_record:
        return None
    
    return PunchRecordResponse.from_orm(punch_record)


# Import the necessary modules for timedelta
from datetime import timedelta