"""Admin audit logs router"""

from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin.dependencies.auth import require_admin
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.rbac import AuditLog

# Removed pagination import - using manual pagination

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/audit-logs", response_class=HTMLResponse)
async def audit_logs_list(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
    current_admin: Employee = Depends(require_admin),
    page: int = Query(1, ge=1),
    action_filter: Optional[str] = Query(None),
    employee_id: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    per_page: int = Query(50, ge=1, le=100),
):
    """Display audit logs with filtering and pagination"""

    # Parse date strings to date objects
    parsed_date_from = None
    parsed_date_to = None

    if date_from and date_from.strip():
        try:
            parsed_date_from = datetime.strptime(date_from, "%Y-%m-%d").date()
        except ValueError:
            pass  # Ignore invalid dates

    if date_to and date_to.strip():
        try:
            parsed_date_to = datetime.strptime(date_to, "%Y-%m-%d").date()
        except ValueError:
            pass  # Ignore invalid dates

    # Build base query
    query = select(AuditLog).join(Employee, AuditLog.employee_id == Employee.id, isouter=True)

    # Apply filters
    if action_filter:
        query = query.where(AuditLog.action == action_filter.upper())

    if employee_id:
        # Try to filter by employee ID or email
        employee_query = select(Employee.id).where(
            (Employee.employee_id == employee_id) | (Employee.email.ilike(f"%{employee_id}%"))
        )
        employee_result = await db.execute(employee_query)
        employee_ids = [row[0] for row in employee_result.all()]
        if employee_ids:
            query = query.where(AuditLog.employee_id.in_(employee_ids))
        else:
            # No matching employees found, return empty result
            query = query.where(AuditLog.employee_id == None)

    if parsed_date_from:
        query = query.where(
            AuditLog.timestamp >= datetime.combine(parsed_date_from, datetime.min.time())
        )

    if parsed_date_to:
        query = query.where(
            AuditLog.timestamp <= datetime.combine(parsed_date_to, datetime.max.time())
        )

    # Order by timestamp descending (newest first)
    query = query.order_by(desc(AuditLog.timestamp))

    # Get total count for pagination
    count_query = select(func.count(AuditLog.id))
    if action_filter:
        count_query = count_query.where(AuditLog.action == action_filter.upper())
    if employee_id:
        if employee_ids:
            count_query = count_query.where(AuditLog.employee_id.in_(employee_ids))
        else:
            count_query = count_query.where(AuditLog.employee_id == None)
    if parsed_date_from:
        count_query = count_query.where(
            AuditLog.timestamp >= datetime.combine(parsed_date_from, datetime.min.time())
        )
    if parsed_date_to:
        count_query = count_query.where(
            AuditLog.timestamp <= datetime.combine(parsed_date_to, datetime.max.time())
        )

    total_result = await db.execute(count_query)
    total_logs = total_result.scalar()

    # Paginate manually
    offset = (page - 1) * per_page
    paginated_query = query.offset(offset).limit(per_page)
    result = await db.execute(paginated_query)
    audit_logs = result.scalars().all()

    # Load employee relationships
    for log in audit_logs:
        if log.employee_id:
            employee_result = await db.execute(
                select(Employee).where(Employee.id == log.employee_id)
            )
            log.employee = employee_result.scalar_one_or_none()
        else:
            log.employee = None

    # Calculate pagination info
    total_pages = (total_logs + per_page - 1) // per_page
    has_prev = page > 1
    has_next = page < total_pages
    prev_page = page - 1 if has_prev else None
    next_page = page + 1 if has_next else None

    return templates.TemplateResponse(
        "audit/list.html",
        {
            "request": request,
            "audit_logs": audit_logs,
            "total_logs": total_logs,
            "page": page,
            "total_pages": total_pages,
            "has_prev": has_prev,
            "has_next": has_next,
            "prev_page": prev_page,
            "next_page": next_page,
            "action_filter": action_filter,
            "employee_id": employee_id,
            "date_from": date_from,
            "date_to": date_to,
            "per_page": per_page,
        },
    )
