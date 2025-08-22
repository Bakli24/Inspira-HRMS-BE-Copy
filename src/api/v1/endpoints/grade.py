"""Grade API endpoints"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_admin_user, get_current_user
from src.core.enums import GradeLevelEnum
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.grade import Grade
from src.schemas.grade_schemas import (
    GradeCreate,
    GradeListResponse,
    GradeResponse,
    GradeUpdate,
)

router = APIRouter(prefix="/grades", tags=["grades"])


@router.get("/", response_model=GradeListResponse)
async def get_grades(
    page: int = Query(1, ge=1, description="Page number"),
    size: int = Query(50, ge=1, le=100, description="Page size"),
    search: Optional[str] = Query(None, description="Search by name or code"),
    level: Optional[GradeLevelEnum] = Query(None, description="Filter by grade level"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get list of grades with pagination and filtering"""
    
    # Build base query
    query = select(Grade)
    
    # Add search filter if provided
    if search:
        query = query.where(
            Grade.name.ilike(f"%{search}%") | Grade.code.ilike(f"%{search}%")
        )
    
    # Add level filter if provided
    if level:
        query = query.where(Grade.level == level)
    
    # Add active status filter if provided
    if is_active is not None:
        query = query.where(Grade.is_active == is_active)
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # Add pagination and ordering
    offset = (page - 1) * size
    query = query.order_by(Grade.level, Grade.name).offset(offset).limit(size)
    
    # Execute query
    result = await db.execute(query)
    grades = result.scalars().all()
    
    # Calculate pagination info
    has_next = offset + size < total
    has_prev = page > 1
    
    return GradeListResponse(
        items=[GradeResponse.model_validate(grade) for grade in grades],
        total=total,
        page=page,
        size=size,
        has_next=has_next,
        has_prev=has_prev,
    )


@router.get("/{grade_id}", response_model=GradeResponse)
async def get_grade(
    grade_id: UUID,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """Get a specific grade by ID"""
    
    query = select(Grade).where(Grade.id == grade_id)
    result = await db.execute(query)
    grade = result.scalar_one_or_none()
    
    if not grade:
        raise HTTPException(
            status_code=404,
            detail="Grade not found"
        )
    
    return GradeResponse.model_validate(grade)


@router.post("/", response_model=GradeResponse, status_code=201)
async def create_grade(
    grade_data: GradeCreate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Create a new grade"""
    
    # Check if code already exists
    existing_query = select(Grade).where(Grade.code == grade_data.code)
    existing_result = await db.execute(existing_query)
    if existing_result.scalar_one_or_none():
        raise HTTPException(
            status_code=400,
            detail="Grade with this code already exists"
        )
    
    # Validate parent grade if provided
    if grade_data.parent_grade_id:
        parent_query = select(Grade).where(Grade.id == grade_data.parent_grade_id)
        parent_result = await db.execute(parent_query)
        if not parent_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail="Parent grade not found"
            )
    
    # Validate salary range
    if grade_data.min_salary and grade_data.max_salary:
        if grade_data.min_salary > grade_data.max_salary:
            raise HTTPException(
                status_code=400,
                detail="Minimum salary cannot be greater than maximum salary"
            )
    
    # Create new grade
    grade_dict = grade_data.model_dump()
    grade_dict['created_by'] = current_user.id
    grade = Grade(**grade_dict)
    
    db.add(grade)
    await db.commit()
    await db.refresh(grade)
    
    return GradeResponse.model_validate(grade)


@router.put("/{grade_id}", response_model=GradeResponse)
async def update_grade(
    grade_id: UUID,
    grade_data: GradeUpdate,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Update an existing grade"""
    
    # Get existing grade
    query = select(Grade).where(Grade.id == grade_id)
    result = await db.execute(query)
    grade = result.scalar_one_or_none()
    
    if not grade:
        raise HTTPException(
            status_code=404,
            detail="Grade not found"
        )
    
    # Check if code already exists (if being updated)
    if grade_data.code and grade_data.code != grade.code:
        existing_query = select(Grade).where(Grade.code == grade_data.code)
        existing_result = await db.execute(existing_query)
        if existing_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail="Grade with this code already exists"
            )
    
    # Validate parent grade if provided
    if grade_data.parent_grade_id:
        # Prevent circular reference
        if grade_data.parent_grade_id == grade_id:
            raise HTTPException(
                status_code=400,
                detail="Grade cannot be its own parent"
            )
        
        parent_query = select(Grade).where(Grade.id == grade_data.parent_grade_id)
        parent_result = await db.execute(parent_query)
        if not parent_result.scalar_one_or_none():
            raise HTTPException(
                status_code=400,
                detail="Parent grade not found"
            )
    
    # Validate salary range
    min_salary = grade_data.min_salary if grade_data.min_salary is not None else grade.min_salary
    max_salary = grade_data.max_salary if grade_data.max_salary is not None else grade.max_salary
    
    if min_salary and max_salary and min_salary > max_salary:
        raise HTTPException(
            status_code=400,
            detail="Minimum salary cannot be greater than maximum salary"
        )
    
    # Update fields
    update_data = grade_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(grade, field, value)
    
    await db.commit()
    await db.refresh(grade)
    
    return GradeResponse.model_validate(grade)


@router.delete("/{grade_id}", status_code=204)
async def delete_grade(
    grade_id: UUID,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user),
):
    """Delete a grade"""
    
    # Get existing grade
    query = select(Grade).where(Grade.id == grade_id)
    result = await db.execute(query)
    grade = result.scalar_one_or_none()
    
    if not grade:
        raise HTTPException(
            status_code=404,
            detail="Grade not found"
        )
    
    # Check if grade has associated employees
    employees_query = select(func.count()).where(
        Employee.grade_id == grade_id
    )
    employees_result = await db.execute(employees_query)
    employee_count = employees_result.scalar()
    
    if employee_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete grade. {employee_count} employees are associated with this grade."
        )
    
    # Check if grade has child grades
    child_grades_query = select(func.count()).where(
        Grade.parent_grade_id == grade_id
    )
    child_grades_result = await db.execute(child_grades_query)
    child_count = child_grades_result.scalar()
    
    if child_count > 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot delete grade. {child_count} child grades are associated with this grade."
        )
    
    await db.delete(grade)
    await db.commit()


@router.get("/levels/", response_model=dict)
async def get_grade_levels(
    current_user: Employee = Depends(get_current_user),
):
    """Get all available grade levels"""
    
    return {
        "levels": [
            {"value": level.value, "label": level.value.replace("_", " ").title()}
            for level in GradeLevelEnum
        ]
    }