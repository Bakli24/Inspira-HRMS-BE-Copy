"""Legal employers management router"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.legal_employers import LegalEmployer

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/", response_class=HTMLResponse)
async def legal_employers_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
):
    """List all legal employers with employee counts, pagination and search"""
    
    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)
    
    # Build base query
    base_query = (
        select(LegalEmployer)
        .order_by(LegalEmployer.name)
    )
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.where(
            LegalEmployer.name.ilike(search_filter)
        )
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_legal_employers = await db.scalar(count_query)
    
    # Apply pagination
    legal_employers_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    legal_employers_result = await db.execute(legal_employers_query)
    legal_employers = legal_employers_result.scalars().all()
    
    # Get employee counts for these legal employers in a single query
    legal_employer_ids = [str(le.id) for le in legal_employers]
    employee_counts_map = {}
    if legal_employer_ids:
        employee_counts_query = (
            select(
                Employee.legal_employer_id,
                func.count(Employee.id).label('employee_count')
            )
            .where(Employee.legal_employer_id.in_(legal_employer_ids))
            .where(Employee.is_active == True)
            .group_by(Employee.legal_employer_id)
        )
        employee_counts_result = await db.execute(employee_counts_query)
        employee_counts_map = {str(le_id): count for le_id, count in employee_counts_result}
    
    # Pre-compute legal employers data with employee counts
    legal_employers_data = []
    for legal_employer in legal_employers:
        legal_employer_data = {
            "id": str(legal_employer.id),
            "name": legal_employer.name,
            "employee_count": employee_counts_map.get(str(legal_employer.id), 0),
            "created_at": getattr(legal_employer, 'created_at', None),
        }
        legal_employers_data.append(legal_employer_data)
    
    # Create pagination result
    pagination_result = PaginationResult(
        items=legal_employers_data,
        total=total_legal_employers or 0,
        page=page,
        per_page=per_page
    )
    
    return templates.TemplateResponse(
        "legal_employers/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "legal-employers",
            "legal_employers": legal_employers_data,
            **pagination_result.to_dict(),
            "current_search": search,
        },
    )


@router.get("/{legal_employer_id}", response_class=HTMLResponse)
async def legal_employer_detail(
    legal_employer_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Legal employer detail page"""
    query = select(LegalEmployer).where(LegalEmployer.id == legal_employer_id)
    result = await db.execute(query)
    legal_employer = result.scalar_one_or_none()
    
    if not legal_employer:
        raise HTTPException(status_code=404, detail="Legal employer not found")
    
    return templates.TemplateResponse(
        "legal_employers/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "legal-employers",
            "legal_employer": legal_employer,
        },
    )


@router.get("/create", response_class=HTMLResponse)
async def legal_employer_create(
    request: Request,
    current_user: Employee = Depends(require_admin),
):
    """Legal employer creation page"""
    return templates.TemplateResponse(
        "legal_employers/create.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "legal-employers",
        },
    )


@router.get("/{legal_employer_id}/edit", response_class=HTMLResponse)
async def legal_employer_edit(
    legal_employer_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Legal employer edit page"""
    query = select(LegalEmployer).where(LegalEmployer.id == legal_employer_id)
    result = await db.execute(query)
    legal_employer = result.scalar_one_or_none()
    
    if not legal_employer:
        raise HTTPException(status_code=404, detail="Legal employer not found")
    
    return templates.TemplateResponse(
        "legal_employers/edit.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "legal-employers",
            "legal_employer": legal_employer,
        },
    )