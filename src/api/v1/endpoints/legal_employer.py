"""Legal Employer API endpoints"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_admin_user
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.legal_employers import LegalEmployer
from src.schemas.legal_employer_schemas import (
    LegalEmployerCreate,
    LegalEmployerListResponse,
    LegalEmployerResponse,
    LegalEmployerUpdate,
)

router = APIRouter(prefix="/legal-employers", tags=["legal-employers"])


@router.get("/", response_model=LegalEmployerListResponse)
async def get_legal_employers(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(50, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search by name"),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Get list of legal employers with pagination and search"""
    
    # Build base query
    query = select(LegalEmployer)
    
    # Add search filter if provided
    if search:
        query = query.where(LegalEmployer.name.ilike(f"%{search}%"))
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # Add pagination
    offset = (page - 1) * size
    query = query.offset(offset).limit(size)
    
    # Execute query
    result = await db.execute(query)
    legal_employers = result.scalars().all()
    
    # Calculate pagination info
    has_next = offset + size < total
    has_prev = page > 1
    
    return LegalEmployerListResponse(
        items=[LegalEmployerResponse.model_validate(le) for le in legal_employers],
        total=total,
        page=page,
        size=size,
        has_next=has_next,
        has_prev=has_prev,
    )


@router.get("/{legal_employer_id}", response_model=LegalEmployerResponse)
async def get_legal_employer(
    legal_employer_id: UUID,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Get a specific legal employer by ID"""
    
    query = select(LegalEmployer).where(LegalEmployer.id == legal_employer_id)
    result = await db.execute(query)
    legal_employer = result.scalar_one_or_none()
    
    if not legal_employer:
        raise HTTPException(
            status_code=404,
            detail="Legal employer not found"
        )
    
    return LegalEmployerResponse.model_validate(legal_employer)


@router.post("/", response_model=LegalEmployerResponse, status_code=201)
async def create_legal_employer(
    legal_employer_data: LegalEmployerCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Create a new legal employer"""
    
    # Check if name already exists
    existing_query = select(LegalEmployer).where(
        LegalEmployer.name == legal_employer_data.name
    )
    existing_result = await db.execute(existing_query)
    if existing_result.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="Legal employer with this name already exists"
        )
    
    # Create new legal employer
    legal_employer = LegalEmployer(**legal_employer_data.model_dump())
    
    db.add(legal_employer)
    await db.commit()
    await db.refresh(legal_employer)
    
    return LegalEmployerResponse.model_validate(legal_employer)


@router.put("/{legal_employer_id}", response_model=LegalEmployerResponse)
async def update_legal_employer(
    legal_employer_id: UUID,
    legal_employer_data: LegalEmployerUpdate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Update an existing legal employer"""
    
    # Get existing legal employer
    query = select(LegalEmployer).where(LegalEmployer.id == legal_employer_id)
    result = await db.execute(query)
    legal_employer = result.scalar_one_or_none()
    
    if not legal_employer:
        raise HTTPException(
            status_code=404,
            detail="Legal employer not found"
        )
    
    # Check if name already exists (if being updated)
    if legal_employer_data.name and legal_employer_data.name != legal_employer.name:
        existing_query = select(LegalEmployer).where(
            LegalEmployer.name == legal_employer_data.name
        )
        existing_result = await db.execute(existing_query)
        if existing_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail="Legal employer with this name already exists"
            )
    
    # Update fields
    update_data = legal_employer_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(legal_employer, field, value)
    
    await db.commit()
    await db.refresh(legal_employer)
    
    return LegalEmployerResponse.model_validate(legal_employer)


@router.delete("/{legal_employer_id}", status_code=204)
async def delete_legal_employer(
    legal_employer_id: UUID,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Delete a legal employer"""
    
    # Get existing legal employer
    query = select(LegalEmployer).where(LegalEmployer.id == legal_employer_id)
    result = await db.execute(query)
    legal_employer = result.scalar_one_or_none()
    
    if not legal_employer:
        raise HTTPException(
            status_code=404,
            detail="Legal employer not found"
        )
    
    # Check if legal employer has associated employees
    from src.models.employee import Employee as EmployeeModel
    employees_query = select(func.count()).where(
        EmployeeModel.legal_employer_id == legal_employer_id
    )
    employees_result = await db.execute(employees_query)
    employee_count = employees_result.scalar()
    
    if employee_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete legal employer. {employee_count} employees are associated with this legal employer."
        )
    
    await db.delete(legal_employer)
    await db.commit()