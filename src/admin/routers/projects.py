"""Admin projects router"""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.project import Project
from ..dependencies.auth import require_admin

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/", response_class=HTMLResponse)
async def projects_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    status: str = Query("", description="Filter by status"),
):
    """List all projects with pagination and search"""

    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)
    
    # Build base query
    base_query = (
        select(Project)
        .options(
            selectinload(Project.location),
            selectinload(Project.project_manager),
            selectinload(Project.technical_lead),
        )
        .order_by(Project.created_at.desc())
    )
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.where(
            or_(
                Project.name.ilike(search_filter),
                Project.project_code.ilike(search_filter),
                Project.client_name.ilike(search_filter),
                Project.domain.ilike(search_filter),
                Project.description.ilike(search_filter),
            )
        )
    
    # Apply status filter
    if status:
        base_query = base_query.where(Project.status == status.upper())
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_projects = await db.scalar(count_query)
    
    # Apply pagination
    projects_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    projects_result = await db.execute(projects_query)
    projects = projects_result.scalars().all()

    # Get employee counts for these projects in a single query (much more efficient)
    project_ids = [project.id for project in projects]
    if project_ids:
        # Use a more efficient query to get employee counts for all projects at once
        employee_counts_query = (
            select(
                func.unnest(Employee.current_project_id).label('project_id'),
                func.count(Employee.id).label('employee_count')
            )
            .where(Employee.current_project_id.op('&&')(project_ids))  # Array overlap operator
            .where(Employee.is_active == True)
            .group_by(func.unnest(Employee.current_project_id))
        )
        employee_counts_result = await db.execute(employee_counts_query)
        employee_counts_map = {str(proj_id): count for proj_id, count in employee_counts_result}
    else:
        employee_counts_map = {}

    # Pre-compute projects data to avoid async issues in templates
    projects_data = []
    for project in projects:
        project_data = {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "client_name": project.client_name,
            "domain": project.domain,
            "start_date": project.start_date,
            "planned_end_date": project.planned_end_date,
            "actual_end_date": project.actual_end_date,
            "status": project.status.value if project.status else "UNKNOWN",
            "location": project.location.name if project.location else "Not specified",
            "project_manager": (
                project.project_manager.full_name
                if project.project_manager
                else "Not assigned"
            ),
            "technical_lead": (
                project.technical_lead.full_name
                if project.technical_lead
                else "Not assigned"
            ),
            "planned_team_size": project.planned_team_size,
            "current_team_size": project.current_team_size,
            "employee_count": employee_counts_map.get(str(project.id), 0),
            "contract_value": project.contract_value,
            "currency": project.currency,
            "is_active": project.is_active,
            "is_billable": project.is_billable,
            "created_at": project.created_at,
        }
        projects_data.append(project_data)

    # Create pagination result
    pagination_result = PaginationResult(
        items=projects_data,
        total=total_projects or 0,
        page=page,
        per_page=per_page
    )

    return templates.TemplateResponse(
        "projects/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "projects",
            "projects": projects_data,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_status": status,
        },
    )


@router.get("/{project_id}", response_class=HTMLResponse)
async def project_detail(
    request: Request,
    project_id: str,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Project detail view"""

    project_result = await db.execute(
        select(Project)
        .options(
            selectinload(Project.location),
            selectinload(Project.project_manager),
            selectinload(Project.technical_lead),
        )
        .where(Project.id == project_id)
    )
    project = project_result.scalar_one_or_none()

    if not project:
        return templates.TemplateResponse(
            "error.html",
            {
                "request": request,
                "current_user": current_user,
                "error": "Project not found",
            },
            status_code=404,
        )

    # Get employees in this project
    employees_result = await db.execute(
        select(Employee)
        .where(Employee.current_project_id.contains([project.id]))
        .where(Employee.is_active == True)
        .order_by(Employee.first_name, Employee.last_name)
    )
    employees = employees_result.scalars().all()

    project_data = {
        "id": str(project.id),
        "name": project.name,
        "project_code": project.project_code,
        "client_name": project.client_name,
        "domain": project.domain,
        "description": project.description,
        "start_date": project.start_date,
        "planned_end_date": project.planned_end_date,
        "actual_end_date": project.actual_end_date,
        "status": project.status.value if project.status else "UNKNOWN",
        "location": project.location.name if project.location else "Not specified",
        "project_manager": (
            project.project_manager.full_name
            if project.project_manager
            else "Not assigned"
        ),
        "technical_lead": (
            project.technical_lead.full_name
            if project.technical_lead
            else "Not assigned"
        ),
        "planned_team_size": project.planned_team_size,
        "current_team_size": project.current_team_size,
        "contract_value": project.contract_value,
        "currency": project.currency,
        "is_active": project.is_active,
        "is_billable": project.is_billable,
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }

    employees_data = [
        {
            "id": str(emp.id),
            "full_name": emp.full_name,
            "email": emp.email,
            "employee_code": emp.employee_code,
            "is_active": emp.is_active,
        }
        for emp in employees
    ]

    return templates.TemplateResponse(
        "projects/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "projects",
            "project": project_data,
            "employees": employees_data,
        },
    )