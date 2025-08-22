"""Admin API routes for AJAX requests"""

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.grade import Grade
from src.models.legal_employers import LegalEmployer

router = APIRouter()


# Grade API endpoints
@router.get("/grades/levels", response_class=JSONResponse)
async def get_grade_levels(
    current_user: Employee = Depends(require_admin),
):
    """Get available grade levels for filter dropdown"""
    # Define standard grade levels
    levels = [
        {"value": "TRAINEE", "label": "Trainee"},
        {"value": "JUNIOR", "label": "Junior"},
        {"value": "SENIOR", "label": "Senior"},
        {"value": "LEAD", "label": "Lead"},
        {"value": "PRINCIPAL", "label": "Principal"},
        {"value": "ARCHITECT", "label": "Architect"},
        {"value": "DIRECTOR", "label": "Director"},
        {"value": "VP", "label": "VP"},
    ]
    
    return {"levels": levels}


@router.get("/grades", response_class=JSONResponse)
async def get_grades_api(
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=10, le=100),
    search: str = Query("", description="Search term"),
    level: str = Query("", description="Filter by level"),
    is_active: str = Query("", description="Filter by active status"),
):
    """Get grades with pagination and filtering for AJAX requests"""
    
    # Create pagination params
    pagination = PaginationParams(page=page, per_page=size)
    
    # Build base query
    base_query = select(Grade).order_by(Grade.name)
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.where(
            or_(
                Grade.name.ilike(search_filter),
                Grade.code.ilike(search_filter),
                Grade.description.ilike(search_filter),
            )
        )
    
    # Apply level filter
    if level:
        base_query = base_query.where(Grade.level == level)
    
    # Apply status filter
    if is_active != "":
        is_active_bool = is_active.lower() == "true"
        base_query = base_query.where(Grade.is_active == is_active_bool)
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_grades = await db.scalar(count_query)
    
    # Apply pagination
    grades_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    grades_result = await db.execute(grades_query)
    grades = grades_result.scalars().all()
    
    # Convert to dict format for JSON response
    grades_data = []
    for grade in grades:
        grade_data = {
            "id": str(grade.id),
            "name": grade.name,
            "code": grade.code,
            "description": grade.description,
            "level": grade.level.value if grade.level else "UNKNOWN",
            "min_salary": float(grade.min_salary) if grade.min_salary else None,
            "max_salary": float(grade.max_salary) if grade.max_salary else None,
            "is_active": grade.is_active,
            "created_at": grade.created_at.isoformat() if grade.created_at else None,
        }
        grades_data.append(grade_data)
    
    # Create pagination result
    pagination_result = PaginationResult(
        items=grades_data,
        total=total_grades or 0,
        page=page,
        per_page=size
    )
    
    return {
        "items": pagination_result.items,
        "total": pagination_result.total,
        "page": pagination_result.page,
        "per_page": pagination_result.per_page,
        "total_pages": pagination_result.total_pages,
    }


@router.delete("/grades/{grade_id}", response_class=JSONResponse)
async def delete_grade_api(
    grade_id: str,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete a grade via API"""
    try:
        # Get the grade
        query = select(Grade).where(Grade.id == grade_id)
        result = await db.execute(query)
        grade = result.scalar_one_or_none()
        
        if not grade:
            raise HTTPException(status_code=404, detail="Grade not found")
        
        # Check if any employees are assigned to this grade
        employee_count_query = select(func.count(Employee.id)).where(Employee.grade_id == grade_id)
        employee_count = await db.scalar(employee_count_query)
        
        if employee_count > 0:
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot delete grade. {employee_count} employees are assigned to this grade."
            )
        
        # Delete the grade
        await db.delete(grade)
        await db.commit()
        
        return {"message": "Grade deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting grade: {str(e)}")


# Legal Employers API endpoints
@router.get("/legal-employers", response_class=JSONResponse)
async def get_legal_employers_api(
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=10, le=100),
    search: str = Query("", description="Search term"),
):
    """Get legal employers with pagination and filtering for AJAX requests"""
    
    # Create pagination params
    pagination = PaginationParams(page=page, per_page=size)
    
    # Build base query
    base_query = select(LegalEmployer).order_by(LegalEmployer.name)
    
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
    
    # Convert to dict format for JSON response
    legal_employers_data = []
    for legal_employer in legal_employers:
        legal_employer_data = {
            "id": str(legal_employer.id),
            "name": legal_employer.name,
            "created_at": legal_employer.created_at.isoformat() if hasattr(legal_employer, 'created_at') and legal_employer.created_at else None,
        }
        legal_employers_data.append(legal_employer_data)
    
    # Create pagination result
    pagination_result = PaginationResult(
        items=legal_employers_data,
        total=total_legal_employers or 0,
        page=page,
        per_page=size
    )
    
    return {
        "items": pagination_result.items,
        "total": pagination_result.total,
        "page": pagination_result.page,
        "per_page": pagination_result.per_page,
        "total_pages": pagination_result.total_pages,
    }


@router.delete("/legal-employers/{legal_employer_id}", response_class=JSONResponse)
async def delete_legal_employer_api(
    legal_employer_id: str,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete a legal employer via API"""
    try:
        # Get the legal employer
        query = select(LegalEmployer).where(LegalEmployer.id == legal_employer_id)
        result = await db.execute(query)
        legal_employer = result.scalar_one_or_none()
        
        if not legal_employer:
            raise HTTPException(status_code=404, detail="Legal employer not found")
        
        # Check if any employees are assigned to this legal employer
        employee_count_query = select(func.count(Employee.id)).where(Employee.legal_employer_id == legal_employer_id)
        employee_count = await db.scalar(employee_count_query)
        
        if employee_count > 0:
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot delete legal employer. {employee_count} employees are assigned to this legal employer."
            )
        
        # Delete the legal employer
        await db.delete(legal_employer)
        await db.commit()
        
        return {"message": "Legal employer deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting legal employer: {str(e)}")