"""Admin locations router"""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.location import Location
from src.models.project import Project
from ..dependencies.auth import require_admin

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/", response_class=HTMLResponse)
async def locations_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    status: str = Query("", description="Filter by status"),
):
    """List all locations with pagination and search"""

    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)
    
    # Build base query
    base_query = select(Location).options(selectinload(Location.country)).order_by(Location.name)
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.where(
            or_(
                Location.name.ilike(search_filter),
                Location.location_code.ilike(search_filter),
                Location.city.ilike(search_filter),
                Location.state.ilike(search_filter),
                Location.address_line1.ilike(search_filter),
            )
        )
    
    # Apply status filter
    if status:
        if status.lower() == "active":
            base_query = base_query.where(Location.is_active == True)
        elif status.lower() == "inactive":
            base_query = base_query.where(Location.is_active == False)
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_locations = await db.scalar(count_query)
    
    # Apply pagination
    locations_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    locations_result = await db.execute(locations_query)
    locations = locations_result.scalars().all()

    # Get employee counts for these locations
    location_ids = [location.id for location in locations]
    employee_counts_query = (
        select(
            Employee.base_location_id,
            func.count(Employee.id).label("employee_count")
        )
        .where(Employee.base_location_id.in_(location_ids))
        .where(Employee.is_active == True)
        .group_by(Employee.base_location_id)
    )
    
    employee_counts_result = await db.execute(employee_counts_query)
    employee_counts_map = {loc_id: count for loc_id, count in employee_counts_result}

    # Pre-compute locations data to avoid async issues in templates
    locations_data = []
    for location in locations:
        location_data = {
            "id": str(location.id),
            "name": location.name,
            "location_code": location.location_code,
            "location_type": (
                location.location_type.value if location.location_type else "UNKNOWN"
            ),
            "city": location.city,
            "state": location.state,
            "country": location.country.name if location.country else "Unknown",
            "address_line1": location.address_line1,
            "phone": location.phone,
            "email": location.email,
            "is_active": location.is_active,
            "capacity": location.capacity,
            "employee_count": employee_counts_map.get(location.id, 0),
            "created_at": location.created_at,
        }
        locations_data.append(location_data)

    # Create pagination result
    pagination_result = PaginationResult(
        items=locations_data,
        total=total_locations or 0,
        page=page,
        per_page=per_page
    )

    return templates.TemplateResponse(
        "locations/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "locations",
            "locations": locations_data,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_status": status,
        },
    )


@router.get("/{location_id}", response_class=HTMLResponse)
async def location_detail(
    request: Request,
    location_id: str,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Location detail view"""

    location_result = await db.execute(
        select(Location)
        .options(selectinload(Location.country))
        .where(Location.id == location_id)
    )
    location = location_result.scalar_one_or_none()

    if not location:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "current_user": current_user,
                "error": "Location not found",
            },
            status_code=404,
        )

    # Get base employees in this location
    base_employees_result = await db.execute(
        select(Employee)
        .where(Employee.base_location_id == location.id)
        .where(Employee.is_active == True)
        .order_by(Employee.first_name, Employee.last_name)
    )
    base_employees = base_employees_result.scalars().all()
    
    # Get employees working at this location (could include those from other base locations)
    work_employees_result = await db.execute(
        select(Employee)
        .where(Employee.base_location_id == location.id)  # For now, same as base
        .where(Employee.is_active == True)
    )
    work_employees = work_employees_result.scalars().all()
    
    # Get projects at this location
    projects_result = await db.execute(
        select(Project)
        .options(
            selectinload(Project.project_manager),
            selectinload(Project.location)
        )
        .where(Project.location_id == location.id)
        .where(Project.is_active == True)
        .order_by(Project.name)
    )
    projects = projects_result.scalars().all()
    
    # Calculate statistics
    total_base_employees = len(base_employees)
    total_work_employees = len(work_employees)
    active_projects = len([p for p in projects if p.status == 'ACTIVE'])
    total_projects = len(projects)
    
    # Calculate capacity utilization
    capacity_utilization = 0
    if location.capacity and location.capacity > 0:
        capacity_utilization = min(100, round((total_base_employees / location.capacity) * 100))
    
    stats = {
        "total_base_employees": total_base_employees,
        "total_work_employees": total_work_employees,
        "active_projects": active_projects,
        "total_projects": total_projects,
        "capacity_utilization": capacity_utilization,
    }

    location_data = {
        "id": str(location.id),
        "name": location.name,
        "location_code": location.location_code,
        "location_type": (
            location.location_type.value if location.location_type else "UNKNOWN"
        ),
        "city": location.city,
        "state": location.state,
        "country": location.country.name if location.country else "Unknown",
        "address_line1": location.address_line1,
        "address_line2": location.address_line2,
        "postal_code": location.postal_code,
        "phone": location.phone,
        "email": location.email,
        "is_active": location.is_active,
        "capacity": location.capacity,
        "created_at": location.created_at,
        "updated_at": location.updated_at,
    }

    # Prepare base employees data
    base_employees_data = []
    for emp in base_employees:
        employee_data = {
            "id": str(emp.id),
            "full_name": emp.full_name,
            "email": emp.email,
            "employee_code": emp.employee_code or emp.employee_id,
            "job_title": getattr(emp, 'job_title', None),
            "department": getattr(emp, 'department', 'Not specified') or 'Not specified',
            "project": 'Not specified',  # Could be enhanced to get current project
            "is_active": emp.is_active,
        }
        base_employees_data.append(employee_data)
    
    # Prepare projects data
    projects_data = []
    for project in projects:
        project_data = {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "client_name": getattr(project, 'client_name', 'Not specified') or 'Not specified',
            "project_manager": project.project_manager.full_name if project.project_manager else 'Not assigned',
            "current_team_size": getattr(project, 'current_team_size', 0) or 0,
            "status": project.status,
        }
        projects_data.append(project_data)

    return templates.TemplateResponse(
        "locations/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "locations",
            "location": location_data,
            "stats": stats,
            "base_employees": base_employees_data,
            "projects": projects_data,
        },
    )