"""Employee management API endpoints"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import List, Optional
from uuid import UUID
from datetime import date

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.country import Country
from src.models.location import Location
from src.models.grade import Grade
from src.models.project import Project
from src.core.enums import EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, MaritalStatusEnum
from src.api.v1.dependencies.auth import (
    get_current_user, 
    get_current_active_user, 
    get_current_hr_user, 
    get_current_admin_user,
    check_employee_access
)

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("", response_model=List[dict])
async def list_employees(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[EmployeeStatusEnum] = None,
    department_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """List all employees with filtering and pagination (requires authentication)"""
    
    query = select(Employee)
    
    # Apply base filters
    filters = [Employee.is_active == True]  # Only show active employees
    
    # Apply permission-based filtering
    if not (current_user.is_admin or current_user.is_hr):
        # Non-admin/HR users can only see employees in their department
        if current_user.department_id:
            filters.append(Employee.department_id == current_user.department_id)
        else:
            # If user has no department, they can only see themselves
            filters.append(Employee.id == current_user.id)
    
    # Apply additional filters
    if status:
        filters.append(Employee.status == status)
    if department_id:
        filters.append(Employee.department_id == department_id)
    
    query = query.where(and_(*filters))
    
    # Apply pagination
    query = query.offset(skip).limit(limit).order_by(Employee.created_at.desc())
    
    result = await session.execute(query)
    employees = result.scalars().all()
    
    return [
        {
            "id": str(emp.id),  # Convert UUID to string
            "employee_id": emp.employee_id,
            "full_name": emp.full_name,
            "display_name": emp.display_name,
            "email": emp.email,
            "status": emp.status,
            "job_title": emp.job_title,
            "department_id": str(emp.department_id) if emp.department_id else None,
            "date_joined": emp.date_joined,
            "is_active": emp.is_active
        }
        for emp in employees
    ]


@router.get("/{employee_id}", response_model=dict)
async def get_employee(
    employee_id: str,
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get employee details by employee ID (requires authentication)"""
    
    result = await session.execute(
        select(Employee).where(Employee.employee_id == employee_id)
    )
    employee = result.scalar_one_or_none()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Check access permissions
    if not check_employee_access(current_user, str(employee.id)):
        raise HTTPException(
            status_code=403, 
            detail="Access denied to employee data"
        )
    
    return {
        "id": str(employee.id),
        "employee_id": employee.employee_id,
        "employee_number": employee.employee_number,
        "title": employee.title,
        "first_name": employee.first_name,
        "middle_name": employee.middle_name,
        "last_name": employee.last_name,
        "suffix": employee.suffix,
        "preferred_name": employee.preferred_name,
        "full_name": employee.full_name,
        "display_name": employee.display_name,
        "email": employee.email,
        "personal_email": employee.personal_email,
        "phone": employee.phone,
        "mobile": employee.mobile,
        "username": employee.username,
        "date_of_birth": employee.date_of_birth,
        "gender": employee.gender,
        "marital_status": employee.marital_status,
        "nationality": employee.nationality,
        "date_joined": employee.date_joined,
        "date_of_confirmation": employee.date_of_confirmation,
        "employment_type": employee.employment_type,
        "status": employee.status,
        "job_title": employee.job_title,
        "job_description": employee.job_description,
        "skills": employee.skills,
        "certifications": employee.certifications,
        "department_id": str(employee.department_id) if employee.department_id else None,
        "grade_id": str(employee.grade_id) if employee.grade_id else None,
        "base_location_id": str(employee.base_location_id) if employee.base_location_id else None,
        "current_project_id": str(employee.current_project_id) if employee.current_project_id else None,
        "manager_l1_id": str(employee.manager_l1_id) if employee.manager_l1_id else None,
        "manager_l2_id": str(employee.manager_l2_id) if employee.manager_l2_id else None,
        "hr_partner_id": str(employee.hr_partner_id) if employee.hr_partner_id else None,
        "is_remote_eligible": employee.is_remote_eligible,
        "work_from_home_days": employee.work_from_home_days,
        "years_of_service": employee.years_of_service,
        "is_new_hire": employee.is_new_hire,
        "needs_password_setup": employee.needs_password_setup,
        "is_active": employee.is_active,
        "is_admin": employee.is_admin,
        "is_hr": employee.is_hr,
        "is_manager": employee.is_manager,
        "bio": employee.bio,
        "profile_picture_url": employee.profile_picture_url,
        "linkedin_url": employee.linkedin_url,
        "created_at": employee.created_at,
        "updated_at": employee.updated_at
    }


@router.get("/search/{query}")
async def search_employees(
    query: str,
    limit: int = Query(20, ge=1, le=100),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Search employees by name, email, or employee ID"""
    
    search_filter = f"%{query.lower()}%"
    
    result = await session.execute(
        select(Employee).where(
            Employee.is_active == True,
            (
                Employee.first_name.ilike(search_filter) |
                Employee.last_name.ilike(search_filter) |
                Employee.email.ilike(search_filter) |
                Employee.employee_id.ilike(search_filter)
            )
        ).limit(limit)
    )
    
    employees = result.scalars().all()
    
    return [
        {
            "id": str(emp.id),
            "employee_id": emp.employee_id,
            "full_name": emp.full_name,
            "display_name": emp.display_name,
            "email": emp.email,
            "job_title": emp.job_title,
            "profile_picture_url": emp.profile_picture_url
        }
        for emp in employees
    ]


# Reference data endpoints
@router.get("/reference/countries", response_model=List[dict])
async def list_countries(
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get list of countries for employee forms"""
    
    result = await session.execute(
        select(Country).where(Country.is_active == True).order_by(Country.name)
    )
    countries = result.scalars().all()
    
    return [
        {
            "id": str(country.id),
            "name": country.name,
            "iso_code_2": country.iso_code_2,
            "iso_code_3": country.iso_code_3,
            "phone_code": country.phone_code,
            "currency_code": country.currency_code,
            "currency_symbol": country.currency_symbol
        }
        for country in countries
    ]


@router.get("/reference/locations", response_model=List[dict])
async def list_locations(
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get list of office locations for employee forms"""
    
    result = await session.execute(
        select(Location).where(Location.is_active == True).order_by(Location.name)
    )
    locations = result.scalars().all()
    
    return [
        {
            "id": str(location.id),
            "name": location.name,
            "location_code": location.location_code,
            "location_type": location.location_type,
            "city": location.city,
            "state": location.state,
            "country_id": str(location.country_id) if location.country_id else None,
            "timezone": location.timezone
        }
        for location in locations
    ]


@router.get("/reference/grades", response_model=List[dict])
async def list_grades(
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get list of employee grades for employee forms"""
    
    result = await session.execute(
        select(Grade).where(Grade.is_active == True).order_by(Grade.sort_order, Grade.name)
    )
    grades = result.scalars().all()
    
    return [
        {
            "id": str(grade.id),
            "name": grade.name,
            "code": grade.code,
            "level": grade.level,
            "description": grade.description,
            "sort_order": grade.sort_order
        }
        for grade in grades
    ]


@router.get("/reference/projects", response_model=List[dict])
async def list_projects(
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get list of active projects for employee assignment"""
    
    result = await session.execute(
        select(Project).where(Project.is_active == True).order_by(Project.name)
    )
    projects = result.scalars().all()
    
    return [
        {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "client_name": project.client_name,
            "status": project.status,
            "domain": project.domain
        }
        for project in projects
    ]


@router.get("/stats/overview")
async def get_employee_stats(
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get employee statistics overview"""
    
    # Get total active employees
    total_result = await session.execute(
        select(Employee).where(Employee.is_active == True)
    )
    total_employees = len(total_result.scalars().all())
    
    # Get employees by status
    status_result = await session.execute(
        select(Employee.status, Employee.id).where(Employee.is_active == True)
    )
    status_counts = {}
    for status, _ in status_result.all():
        status_counts[status] = status_counts.get(status, 0) + 1
    
    # Get new hires (joined in last 90 days)
    from datetime import datetime, timedelta
    ninety_days_ago = datetime.now().date() - timedelta(days=90)
    new_hires_result = await session.execute(
        select(Employee).where(
            Employee.is_active == True,
            Employee.date_joined >= ninety_days_ago
        )
    )
    new_hires = len(new_hires_result.scalars().all())
    
    return {
        "total_employees": total_employees,
        "status_breakdown": status_counts,
        "new_hires_last_90_days": new_hires,
        "active_count": status_counts.get("ACTIVE", 0),
        "on_leave_count": status_counts.get("ON_LEAVE", 0),
        "probation_count": status_counts.get("PROBATION", 0)
    }