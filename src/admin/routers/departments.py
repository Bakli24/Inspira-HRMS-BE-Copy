"""Department management routes for admin portal"""

from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.departments import Department

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("", response_class=HTMLResponse)
async def departments_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    status: str = Query("", description="Filter by status"),
):
    """List all departments with employee counts, pagination and search"""
    
    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)
    
    # Build base query with employee count
    base_query = (
        select(Department)
        .order_by(Department.name)
    )
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.where(
            or_(
                Department.name.ilike(search_filter),
                Department.code.ilike(search_filter),
                Department.description.ilike(search_filter),
            )
        )
    
    # Apply status filter
    if status:
        if status.lower() == "active":
            base_query = base_query.where(Department.is_active == True)
        elif status.lower() == "inactive":
            base_query = base_query.where(Department.is_active == False)
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_departments = await db.scalar(count_query)
    
    # Apply pagination
    departments_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    departments_result = await db.execute(departments_query)
    departments = departments_result.scalars().all()
    
    # Get employee counts for these departments
    department_ids = [dept.id for dept in departments]
    employee_counts_query = (
        select(
            Employee.department_id,
            func.count(Employee.id).label("employee_count")
        )
        .where(Employee.department_id.in_(department_ids))
        .where(Employee.is_active == True)
        .group_by(Employee.department_id)
    )
    
    employee_counts_result = await db.execute(employee_counts_query)
    employee_counts_map = {dept_id: count for dept_id, count in employee_counts_result}
    
    # Prepare department data
    departments_data = []
    for dept in departments:
        dept_data = {
            "id": str(dept.id),
            "name": dept.name,
            "code": dept.code,
            "description": dept.description,
            "is_active": dept.is_active,
            "employee_count": employee_counts_map.get(dept.id, 0),
            "created_at": dept.created_at,
        }
        departments_data.append(dept_data)
    
    # Create pagination result
    pagination_result = PaginationResult(
        items=departments_data,
        total=total_departments or 0,
        page=page,
        per_page=per_page
    )

    return templates.TemplateResponse(
        "departments/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "departments",
            "departments": departments_data,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_status": status,
        },
    )


@router.get("/{department_id}", response_class=HTMLResponse)
async def department_detail(
    department_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed information about a specific department"""
    
    # Get the department
    department_result = await db.execute(
        select(Department).where(Department.id == department_id)
    )
    department = department_result.scalar_one_or_none()

    if not department:
        raise HTTPException(status_code=404, detail="Department not found")

    # Get employees in this department with related data
    employees_result = await db.execute(
        select(Employee)
        .where(Employee.department_id == department.id)
        .options(
            selectinload(Employee.base_location),
            selectinload(Employee.grade),
            selectinload(Employee.legal_employer),
            selectinload(Employee.manager_l1),
        )
        .order_by(Employee.first_name, Employee.last_name)
    )
    employees = employees_result.scalars().all()

    # Prepare department data
    department_data = {
        "id": str(department.id),
        "name": department.name,
        "code": department.code,
        "description": department.description,
        "is_active": department.is_active,
        "created_at": department.created_at,
    }

    # Prepare employees data
    employees_data = []
    for employee in employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "job_title": employee.job_title,
            "is_active": employee.is_active,
            "is_manager": employee.is_manager,
            "location": (
                employee.base_location.name
                if employee.base_location
                else "Not specified"
            ),
            "project": "Multiple projects" if employee.current_project_id and len(employee.current_project_id) > 1 else "Not assigned",
            "manager": (
                employee.manager_l1.full_name if employee.manager_l1 else "No manager"
            ),
        }
        employees_data.append(emp_data)

    # Calculate stats
    total_employees = len(employees)
    active_employees = len([e for e in employees if e.is_active])
    managers = len([e for e in employees if e.is_manager])

    stats = {
        "total_employees": total_employees,
        "active_employees": active_employees,
        "inactive_employees": total_employees - active_employees,
        "managers": managers,
    }

    return templates.TemplateResponse(
        "departments/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "departments",
            "department": department_data,
            "employees": employees_data,
            "stats": stats,
        },
    )
