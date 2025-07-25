from datetime import datetime, date
from typing import List, Optional, Dict
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from src.db.database import get_async_session
from src.api.v1.dependencies.auth import get_current_user, get_current_hr_user, get_current_manager_user
from src.models.employee import Employee
from src.models.leave import HolidayType, LeaveType, LeaveStatus
from src.services.leave_service import LeaveService
from src.schemas.leave_schemas import (
    # Holiday schemas
    HolidayCreate, HolidayUpdate, HolidayResponse, HolidayListQuery, HolidayListResponse,
    # Leave balance schemas
    LeaveBalanceCreate, LeaveBalanceUpdate, LeaveBalanceResponse, LeaveBalanceListQuery, LeaveBalanceListResponse,
    # Leave application schemas
    LeaveApplicationCreate, LeaveApplicationUpdate, LeaveApplicationResponse, 
    LeaveApplicationListQuery, LeaveApplicationListResponse, LeaveApplicationApproval,
    # Statistics schemas
    LeaveStatistics, LeaveSummary
)

router = APIRouter(prefix="/leave", tags=["leave"])


# Holiday Management Endpoints
@router.post("/holidays", response_model=HolidayResponse)
async def create_holiday(
    holiday_data: HolidayCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user)
):
    """Create a new holiday (HR only)"""
    service = LeaveService(db)
    holiday = await service.create_holiday(holiday_data, current_user.id)
    
    return HolidayResponse(
        holiday_id=str(holiday.holiday_id),
        name=holiday.name,
        description=holiday.description,
        holiday_date=holiday.holiday_date,
        type=holiday.type,
        location_id=str(holiday.location_id) if holiday.location_id else None,
        is_active=holiday.is_active,
        is_recurring=holiday.is_recurring,
        created_at=holiday.created_at,
        updated_at=holiday.updated_at,
        created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
        updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
        location_name=holiday.location.name if holiday.location else None,
        created_by_name=holiday.created_by.full_name if holiday.created_by else None
    )


@router.get("/holidays", response_model=HolidayListResponse)
async def get_holidays(
    year: Optional[int] = Query(None, ge=2020, le=2050),
    month: Optional[int] = Query(None, ge=1, le=12),
    type: Optional[HolidayType] = Query(None),
    location_id: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get holidays with filtering"""
    service = LeaveService(db)
    
    location_uuid = UUID(location_id) if location_id else None
    holidays, total = await service.get_holidays(
        year=year,
        month=month,
        holiday_type=type,
        location_id=location_uuid,
        is_active=is_active,
        skip=skip,
        limit=limit
    )
    
    holiday_responses = [
        HolidayResponse(
            holiday_id=str(holiday.holiday_id),
            name=holiday.name,
            description=holiday.description,
            holiday_date=holiday.holiday_date,
            type=holiday.type,
            location_id=str(holiday.location_id) if holiday.location_id else None,
            is_active=holiday.is_active,
            is_recurring=holiday.is_recurring,
            created_at=holiday.created_at,
            updated_at=holiday.updated_at,
            created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
            updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
            location_name=holiday.location.name if holiday.location else None,
            created_by_name=holiday.created_by.full_name if holiday.created_by else None
        )
        for holiday in holidays
    ]
    
    return HolidayListResponse(
        holidays=holiday_responses,
        total=total,
        skip=skip,
        limit=limit
    )


@router.get("/holidays/{holiday_id}", response_model=HolidayResponse)
async def get_holiday(
    holiday_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get holiday by ID"""
    service = LeaveService(db)
    holiday = await service.get_holiday(UUID(holiday_id))
    
    if not holiday:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Holiday not found"
        )
    
    return HolidayResponse(
        holiday_id=str(holiday.holiday_id),
        name=holiday.name,
        description=holiday.description,
        holiday_date=holiday.holiday_date,
        type=holiday.type,
        location_id=str(holiday.location_id) if holiday.location_id else None,
        is_active=holiday.is_active,
        is_recurring=holiday.is_recurring,
        created_at=holiday.created_at,
        updated_at=holiday.updated_at,
        created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
        updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
        location_name=holiday.location.name if holiday.location else None,
        created_by_name=holiday.created_by.full_name if holiday.created_by else None
    )


@router.put("/holidays/{holiday_id}", response_model=HolidayResponse)
async def update_holiday(
    holiday_id: str,
    holiday_data: HolidayUpdate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user)
):
    """Update holiday (HR only)"""
    service = LeaveService(db)
    holiday = await service.update_holiday(UUID(holiday_id), holiday_data, current_user.id)
    
    if not holiday:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Holiday not found"
        )
    
    return HolidayResponse(
        holiday_id=str(holiday.holiday_id),
        name=holiday.name,
        description=holiday.description,
        holiday_date=holiday.holiday_date,
        type=holiday.type,
        location_id=str(holiday.location_id) if holiday.location_id else None,
        is_active=holiday.is_active,
        is_recurring=holiday.is_recurring,
        created_at=holiday.created_at,
        updated_at=holiday.updated_at,
        created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
        updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
        location_name=holiday.location.name if holiday.location else None,
        created_by_name=holiday.created_by.full_name if holiday.created_by else None
    )


@router.delete("/holidays/{holiday_id}")
async def delete_holiday(
    holiday_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_user)
):
    """Delete holiday (HR only)"""
    service = LeaveService(db)
    deleted = await service.delete_holiday(UUID(holiday_id))
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Holiday not found"
        )
    
    return {"message": "Holiday deleted successfully"}


@router.get("/holidays/upcoming", response_model=List[HolidayResponse])
async def get_upcoming_holidays(
    days_ahead: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get upcoming holidays"""
    service = LeaveService(db)
    holidays = await service.get_upcoming_holidays(
        location_id=current_user.work_location_id,
        days_ahead=days_ahead
    )
    
    return [
        HolidayResponse(
            holiday_id=str(holiday.holiday_id),
            name=holiday.name,
            description=holiday.description,
            holiday_date=holiday.holiday_date,
            type=holiday.type,
            location_id=str(holiday.location_id) if holiday.location_id else None,
            is_active=holiday.is_active,
            is_recurring=holiday.is_recurring,
            created_at=holiday.created_at,
            updated_at=holiday.updated_at,
            created_by_id=str(holiday.created_by_id) if holiday.created_by_id else None,
            updated_by_id=str(holiday.updated_by_id) if holiday.updated_by_id else None,
            location_name=holiday.location.name if holiday.location else None,
            created_by_name=holiday.created_by.full_name if holiday.created_by else None
        )
        for holiday in holidays
    ]


# Leave Application Endpoints
@router.post("/applications", response_model=LeaveApplicationResponse)
async def create_leave_application(
    application_data: LeaveApplicationCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Create leave application"""
    # Check if employee has sufficient leave balance
    service = LeaveService(db)
    balances = await service.get_employee_leave_balances(
        current_user.id, 
        application_data.start_date.year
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
            application_data.start_date,
            application_data.end_date,
            current_user.id
        )
        
        if application_data.is_half_day:
            working_days = 0.5
        
        if working_days > leave_balance.available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient leave balance. Available: {leave_balance.available}, Requested: {working_days}"
            )
    
    application = await service.create_leave_application(current_user.id, application_data)
    
    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type=application.leave_type,
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=str(application.reviewed_by_id) if application.reviewed_by_id else None,
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=str(application.hr_approved_by_id) if application.hr_approved_by_id else None,
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=application.reviewed_by.full_name if application.reviewed_by else None,
        hr_approver_name=application.hr_approved_by.full_name if application.hr_approved_by else None,
        created_at=application.created_at,
        updated_at=application.updated_at
    )


@router.get("/applications", response_model=LeaveApplicationListResponse)
async def get_leave_applications(
    employee_id: Optional[str] = Query(None),
    leave_type: Optional[LeaveType] = Query(None),
    status: Optional[LeaveStatus] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    year: Optional[int] = Query(None, ge=2020, le=2050),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get leave applications with filtering"""
    service = LeaveService(db)
    
    # Access control: employees can only see their own applications
    # HR and managers can see all applications
    query_employee_id = None
    if employee_id:
        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            if UUID(employee_id) != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied. You can only view your own applications."
                )
        query_employee_id = UUID(employee_id)
    else:
        # If no employee_id specified and user is not HR/manager, show only their applications
        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            query_employee_id = current_user.id
    
    applications, total = await service.get_leave_applications(
        employee_id=query_employee_id,
        leave_type=leave_type,
        status=status,
        start_date=start_date,
        end_date=end_date,
        year=year,
        skip=skip,
        limit=limit
    )
    
    application_responses = [
        LeaveApplicationResponse(
            id=str(app.id),
            employee_id=str(app.employee_id),
            leave_type=app.leave_type,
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
            hr_approved_by_id=str(app.hr_approved_by_id) if app.hr_approved_by_id else None,
            hr_approved_on=app.hr_approved_on,
            hr_comments=app.hr_comments,
            duration_text=app.duration_text,
            is_pending=app.is_pending,
            is_approved=app.is_approved,
            employee_name=app.employee.full_name if app.employee else None,
            reviewer_name=app.reviewed_by.full_name if app.reviewed_by else None,
            hr_approver_name=app.hr_approved_by.full_name if app.hr_approved_by else None,
            created_at=app.created_at,
            updated_at=app.updated_at
        )
        for app in applications
    ]
    
    return LeaveApplicationListResponse(
        applications=application_responses,
        total=total,
        skip=skip,
        limit=limit
    )


@router.get("/applications/{application_id}", response_model=LeaveApplicationResponse)
async def get_leave_application(
    application_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get leave application by ID"""
    service = LeaveService(db)
    application = await service.get_leave_application(UUID(application_id))
    
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave application not found"
        )
    
    # Access control
    if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        if application.employee_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
    
    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type=application.leave_type,
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=str(application.reviewed_by_id) if application.reviewed_by_id else None,
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=str(application.hr_approved_by_id) if application.hr_approved_by_id else None,
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=application.reviewed_by.full_name if application.reviewed_by else None,
        hr_approver_name=application.hr_approved_by.full_name if application.hr_approved_by else None,
        created_at=application.created_at,
        updated_at=application.updated_at
    )


@router.put("/applications/{application_id}/approve", response_model=LeaveApplicationResponse)
async def approve_leave_application(
    application_id: str,
    approval_data: LeaveApplicationApproval,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_manager_user)
):
    """Approve or reject leave application (Manager/HR only)"""
    service = LeaveService(db)
    
    # Determine if this is HR approval
    is_hr_approval = current_user.is_hr or current_user.is_admin
    
    application = await service.approve_leave_application(
        UUID(application_id),
        approval_data,
        current_user.id,
        is_hr_approval
    )
    
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave application not found"
        )
    
    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type=application.leave_type,
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=str(application.reviewed_by_id) if application.reviewed_by_id else None,
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=str(application.hr_approved_by_id) if application.hr_approved_by_id else None,
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=application.reviewed_by.full_name if application.reviewed_by else None,
        hr_approver_name=application.hr_approved_by.full_name if application.hr_approved_by else None,
        created_at=application.created_at,
        updated_at=application.updated_at
    )


@router.put("/applications/{application_id}/cancel", response_model=LeaveApplicationResponse)
async def cancel_leave_application(
    application_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Cancel leave application (Employee action)"""
    service = LeaveService(db)
    application = await service.cancel_leave_application(UUID(application_id), current_user.id)
    
    if not application:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Leave application not found or cannot be cancelled"
        )
    
    return LeaveApplicationResponse(
        id=str(application.id),
        employee_id=str(application.employee_id),
        leave_type=application.leave_type,
        start_date=application.start_date,
        end_date=application.end_date,
        total_days=application.total_days,
        working_days=application.working_days,
        reason=application.reason,
        emergency_contact=application.emergency_contact,
        is_half_day=application.is_half_day,
        status=application.status,
        applied_on=application.applied_on,
        reviewed_by_id=str(application.reviewed_by_id) if application.reviewed_by_id else None,
        reviewed_on=application.reviewed_on,
        reviewer_comments=application.reviewer_comments,
        hr_approved_by_id=str(application.hr_approved_by_id) if application.hr_approved_by_id else None,
        hr_approved_on=application.hr_approved_on,
        hr_comments=application.hr_comments,
        duration_text=application.duration_text,
        is_pending=application.is_pending,
        is_approved=application.is_approved,
        employee_name=application.employee.full_name if application.employee else None,
        reviewer_name=application.reviewed_by.full_name if application.reviewed_by else None,
        hr_approver_name=application.hr_approved_by.full_name if application.hr_approved_by else None,
        created_at=application.created_at,
        updated_at=application.updated_at
    )


# Leave Balance Endpoints
@router.get("/balances", response_model=List[LeaveBalanceResponse])
async def get_leave_balances(
    employee_id: Optional[str] = Query(None),
    year: Optional[int] = Query(None, ge=2020, le=2050),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get leave balances"""
    service = LeaveService(db)
    
    # Access control
    query_employee_id = current_user.id
    if employee_id:
        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            if UUID(employee_id) != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied. You can only view your own leave balances."
                )
        query_employee_id = UUID(employee_id)
    
    balances = await service.get_employee_leave_balances(query_employee_id, year)
    
    return [
        LeaveBalanceResponse(
            id=str(balance.id),
            employee_id=str(balance.employee_id),
            leave_type=balance.leave_type,
            year=balance.year,
            total_entitled=balance.total_entitled,
            used=balance.used,
            available=balance.available,
            carried_forward=balance.carried_forward,
            remaining=balance.available,
            is_active=balance.is_active,
            created_at=balance.created_at,
            updated_at=balance.updated_at
        )
        for balance in balances
    ]


# Statistics Endpoints
@router.get("/statistics", response_model=Dict)
async def get_leave_statistics(
    year: Optional[int] = Query(None, ge=2020, le=2050),
    employee_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user)
):
    """Get leave statistics"""
    service = LeaveService(db)
    
    # Access control for employee-specific stats
    query_employee_id = None
    if employee_id:
        if not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
            if UUID(employee_id) != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied"
                )
        query_employee_id = UUID(employee_id)
    elif not (current_user.is_hr or current_user.is_manager or current_user.is_admin):
        # Non-privileged users can only see their own stats
        query_employee_id = current_user.id
    
    stats = await service.get_leave_statistics(year, query_employee_id)
    return stats