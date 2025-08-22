"""Leave management routes for admin portal"""

from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.leave import LeaveApplication, LeaveType, LeaveStatus

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("", response_class=HTMLResponse)
async def leaves_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    status: str = Query("", description="Filter by status"),
    leave_type: str = Query("", description="Filter by leave type"),
):
    """List all leave applications with pagination and search"""
    
    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)
    
    # Build base query with related data
    base_query = (
        select(LeaveApplication)
        .options(
            selectinload(LeaveApplication.employee),
            selectinload(LeaveApplication.leave_type_obj),
        )
        .order_by(LeaveApplication.applied_on.desc())
    )
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.join(Employee).where(
            or_(
                Employee.first_name.ilike(search_filter),
                Employee.last_name.ilike(search_filter),
                Employee.employee_id.ilike(search_filter),
                Employee.email.ilike(search_filter),
                LeaveApplication.reason.ilike(search_filter),
            )
        )
    
    # Apply status filter
    if status:
        try:
            status_enum = LeaveStatus(status.upper())
            base_query = base_query.where(LeaveApplication.status == status_enum)
        except ValueError:
            pass  # Invalid status, ignore filter
    
    # Apply leave type filter
    if leave_type:
        base_query = base_query.join(LeaveType).where(
            LeaveType.id == leave_type
        )
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_leaves = await db.scalar(count_query)
    
    # Apply pagination
    leaves_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    leaves_result = await db.execute(leaves_query)
    leaves = leaves_result.scalars().all()
    
    # Get leave types for filter dropdown
    leave_types_result = await db.execute(
        select(LeaveType).order_by(LeaveType.name)
    )
    leave_types = leave_types_result.scalars().all()
    
    # Prepare leave data
    leaves_data = []
    for leave in leaves:
        leave_data = {
            "id": str(leave.id),
            "employee_name": leave.employee.full_name if leave.employee else "Unknown",
            "employee_id": leave.employee.employee_id if leave.employee else "N/A",
            "employee_email": leave.employee.email if leave.employee else "N/A",
            "leave_type": leave.leave_type_obj.name if leave.leave_type_obj else "Unknown",
            "start_date": leave.start_date,
            "end_date": leave.end_date,
            "days_applied": leave.working_days,
            "status": leave.status,
            "reason": leave.reason,
            "applied_date": leave.applied_on,
            "approved_date": leave.reviewed_on,
            "approver_comments": leave.reviewer_comments,
        }
        leaves_data.append(leave_data)
    
    # Create pagination result
    pagination_result = PaginationResult(
        items=leaves_data,
        total=total_leaves or 0,
        page=page,
        per_page=per_page
    )

    return templates.TemplateResponse(
        "leaves/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "leaves",
            "leaves": leaves_data,
            "leave_types": leave_types,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_status": status,
            "current_leave_type": leave_type,
            "leave_statuses": [status.value for status in LeaveStatus],
        },
    )


@router.get("/{leave_id}", response_class=HTMLResponse)
async def leave_detail(
    leave_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed information about a specific leave application"""
    
    # Get the leave application
    leave_result = await db.execute(
        select(LeaveApplication)
        .options(
            selectinload(LeaveApplication.employee).selectinload(Employee.department),
            selectinload(LeaveApplication.employee).selectinload(Employee.manager_l1),
            selectinload(LeaveApplication.leave_type_obj),
            selectinload(LeaveApplication.reviewed_by),
        )
        .where(LeaveApplication.id == leave_id)
    )
    leave = leave_result.scalar_one_or_none()

    if not leave:
        raise HTTPException(status_code=404, detail="Leave application not found")

    # Prepare leave data
    leave_data = {
        "id": str(leave.id),
        "employee": {
            "id": str(leave.employee.id) if leave.employee else None,
            "name": leave.employee.full_name if leave.employee else "Unknown",
            "employee_id": leave.employee.employee_id if leave.employee else "N/A",
            "email": leave.employee.email if leave.employee else "N/A",
            "department": leave.employee.department.name if leave.employee and leave.employee.department else "Unknown",
            "manager": leave.employee.manager_l1.full_name if leave.employee and leave.employee.manager_l1 else "No manager",
        },
        "leave_type": {
            "id": str(leave.leave_type_obj.id) if leave.leave_type_obj else None,
            "name": leave.leave_type_obj.name if leave.leave_type_obj else "Unknown",
        },
        "start_date": leave.start_date,
        "end_date": leave.end_date,
        "days_applied": leave.working_days,
        "status": leave.status,
        "reason": leave.reason,
        "applied_date": leave.applied_on,
        "approved_date": leave.reviewed_on,
        "approved_by": leave.reviewed_by.full_name if leave.reviewed_by else None,
        "approver_comments": leave.reviewer_comments,
        "created_at": leave.created_at,
        "updated_at": leave.updated_at,
    }

    return templates.TemplateResponse(
        "leaves/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "leaves",
            "leave": leave_data,
        },
    )


@router.post("/{leave_id}/approve", response_class=HTMLResponse)
async def approve_leave(
    leave_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Approve a leave application"""
    
    # Get the leave application
    leave_result = await db.execute(
        select(LeaveApplication).where(LeaveApplication.id == leave_id)
    )
    leave = leave_result.scalar_one_or_none()

    if not leave:
        raise HTTPException(status_code=404, detail="Leave application not found")
    
    if leave.status != LeaveStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending leaves can be approved")

    # Update leave status
    leave.status = LeaveStatus.APPROVED
    leave.reviewed_on = leave.applied_on
    leave.reviewed_by_id = current_user.id
    leave.reviewer_comments = "Approved by admin"
    
    await db.commit()
    
    return templates.TemplateResponse(
        "leaves/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "leaves",
            "leave": leave,
            "success_message": "Leave application approved successfully",
        },
    )


@router.post("/{leave_id}/reject", response_class=HTMLResponse)
async def reject_leave(
    leave_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Reject a leave application"""
    
    # Get the leave application
    leave_result = await db.execute(
        select(LeaveApplication).where(LeaveApplication.id == leave_id)
    )
    leave = leave_result.scalar_one_or_none()

    if not leave:
        raise HTTPException(status_code=404, detail="Leave application not found")
    
    if leave.status != LeaveStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending leaves can be rejected")

    # Update leave status
    leave.status = LeaveStatus.REJECTED
    leave.reviewed_by_id = current_user.id
    leave.reviewer_comments = "Rejected by admin"
    
    await db.commit()
    
    return templates.TemplateResponse(
        "leaves/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "leaves",
            "leave": leave,
            "success_message": "Leave application rejected successfully",
        },
    )