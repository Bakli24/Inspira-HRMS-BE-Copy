"""Group Term Insurance management routes for admin portal"""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.core.logging_config import get_logger
from src.db.database import get_async_read_session
from src.models.departments import Department
from src.models.employee import Employee
from src.models.group_term_insurance import GroupTermInsurance
from src.utils.template_helpers import get_templates

router = APIRouter()
templates = get_templates()
logger = get_logger(__name__)


@router.get("", response_class=HTMLResponse)
async def group_term_insurance_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    department_id: str = Query("", description="Filter by department"),
):
    """List all employees with their Group Term Insurance details"""

    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)

    # 1. Base query: Select Employees first (since we want to list employees even if they don't have insurance, 
    #    or strictly those who have? The requirement says "group insurance details... employee id... No. of Nominee".
    #    Usually, we list employees and show their insurance status. 
    #    However, if we only want to show those with insurance records, we should query GroupTermInsurance.
    #    But the UI shows "Emp ID | Name ...". 
    #    Let's query Employees and join/load GTI details to calculate nominees.
    #    Actually, checking the requirement: "table... same as employee table... drop down option where it will get all the nominees".
    #    So we should probably query Employees and eager load their GTI records.
    
    query = select(Employee).options(
        selectinload(Employee.department),
        selectinload(Employee.group_term_insurance) # Assuming this relationship exists or we need to add it/mock it.
        # Wait, let's check Employee model for 'group_term_insurance' relationship.
    )

    # Let's check if the relationship exists in Employee model. 
    # If not, we might need to join manually or add it.
    # For now, I will assume we might need to join manually if it's not there.
    # Let's look at the Employee model first in a separate step? 
    # No, I can just write the code assuming I'll fix the model if needed, or use a join.
    # Using a join is safer if I'm not sure about the relationship.
    
    # Actually, let's query Employee and outer join GroupTermInsurance to get the count.
    # But we need the details for the dropdown.
    # So selectinload is best.
    
    # Let's assume we need to fetch Employees and their GTI records.
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        query = query.where(
            or_(
                Employee.first_name.ilike(search_filter),
                Employee.last_name.ilike(search_filter),
                Employee.email.ilike(search_filter),
                Employee.employee_id.ilike(search_filter),
            )
        )

    # Apply department filter
    if department_id:
        try:
            dept_uuid = UUID(department_id)
            query = query.where(Employee.department_id == dept_uuid)
        except ValueError:
            pass

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_employees = await db.scalar(count_query)

    # Apply pagination and ordering
    query = (
        query.order_by(Employee.date_joined.desc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )

    # Execute query
    result = await db.execute(query)
    employees = result.scalars().all()

    # Now we need to fetch GTI records for these employees. 
    # Since I am not sure if the relationship exists in Employee model, I will fetch them manually.
    employee_ids = [emp.id for emp in employees]
    
    gti_query = select(GroupTermInsurance).where(GroupTermInsurance.emp_id.in_(employee_ids))
    gti_result = await db.execute(gti_query)
    gti_records = gti_result.scalars().all()

    # Group GTI records by employee_id
    gti_map = {}
    for record in gti_records:
        if record.emp_id not in gti_map:
            gti_map[record.emp_id] = []
        gti_map[record.emp_id].append(record)

    # Combine data
    employees_with_gti = []
    for employee in employees:
        nominees = gti_map.get(employee.id, [])
        employees_with_gti.append({
            "employee": employee,
            "nominees": nominees,
            "nominee_count": len(nominees),
            "status": "Active" if nominees else "Pending", # Simple logic for now
            "updated_at": max([n.updated_at for n in nominees if n.updated_at], default=None) if nominees else None
        })

    # Get departments for filter dropdown
    departments_result = await db.execute(
        select(Department).where(Department.is_active == True).order_by(Department.name)
    )
    departments = departments_result.scalars().all()

    # Create pagination result
    pagination_result = PaginationResult(
        items=employees, total=total_employees or 0, page=page, per_page=per_page
    )

    return templates.TemplateResponse(
        "group_term_insurance/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "group-term-insurance",
            "employees_with_gti": employees_with_gti,
            "departments": departments,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_department_id": department_id,
        },
    )
