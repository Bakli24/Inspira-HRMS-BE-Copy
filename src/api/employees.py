"""Employee management API endpoints"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.dependencies.auth import (
    check_employee_access,
    get_current_active_user,
    get_current_hr_user,
    require_roles,
)
from src.core.enums import EmployeeStatusEnum
from src.db.database import get_async_read_session, get_async_session
from src.models.country import Country
from src.models.departments import Department
from src.models.employee import Employee
from src.models.grade import Grade
from src.models.location import Location
from src.models.project import Project
from src.utils.pagination import (
    PaginationParams,
    create_paginated_response,
    create_pagination_params,
    get_offset_limit,
)

router = APIRouter(prefix="/employees", tags=["employees"])


@router.get("/my-reports/lookup")
async def get_my_reports(
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """Get all active direct reports for the current user"""
    result = await session.execute(
        select(Employee).where(
            and_(
                Employee.manager_l1_id == current_user.id,
                Employee.is_active == True
            )
        )
    )
    reports = result.scalars().all()
    return [{
        "id": str(r.id),
        "employee_id": r.employee_id,
        "full_name": r.full_name,
        "email": r.email,
        "job_title": r.job_title
    } for r in reports]


@router.get("")
async def list_employees(
    pagination: PaginationParams = Depends(create_pagination_params),
    status: EmployeeStatusEnum | None = None,
    department_id: UUID | None = None,
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_read_session),  # Use read replica for listing
):
    """List all employees with filtering and pagination (requires authentication)"""

    query = select(Employee).options(
        selectinload(Employee.department),
        selectinload(Employee.grade),
        selectinload(Employee.base_location),
        selectinload(Employee.manager_l1),
        selectinload(Employee.manager_l2),
    )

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

    base_query = query.where(and_(*filters))

    # Get total count for pagination
    count_query = select(func.count(Employee.id)).where(and_(*filters))
    count_result = await session.execute(count_query)
    total_count = count_result.scalar()

    # Apply pagination
    offset, limit = get_offset_limit(pagination.page, pagination.page_size)
    paginated_query = base_query.offset(offset).limit(limit).order_by(Employee.created_at.desc())

    result = await session.execute(paginated_query)
    employees = result.scalars().all()

    employee_data = [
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
            "is_active": emp.is_active,
        }
        for emp in employees
    ]

    return create_paginated_response(
        data=employee_data,
        page=pagination.page,
        page_size=pagination.page_size,
        total_count=total_count,
    )


@router.get("/lookup")
async def lookup_employee(
    email: str | None = Query(None, description="Employee email address"),
    employee_id: str | None = Query(None, description="Employee ID"),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """
    Get minimal employee details by email or employee ID.
    Returns basic information: UUID, employee_id, name, email.
    """

    print("🔍 LOOKUP_DEBUG: Starting employee lookup")
    print(f"🔍 LOOKUP_DEBUG: Email param: {email}")
    print(f"🔍 LOOKUP_DEBUG: Employee_id param: {employee_id}")
    print(f"🔍 LOOKUP_DEBUG: Current user: {current_user.employee_id} ({current_user.email})")

    if not email and not employee_id:
        print("🔍 LOOKUP_DEBUG: ERROR - No search parameters provided")
        raise HTTPException(status_code=400, detail="Either email or employee_id must be provided")

    # Build query conditions
    conditions = [Employee.is_active == True]
    search_type = None
    search_term = None

    if email:
        search_term = email.strip()
        search_type = "email"
        conditions.append(Employee.email.ilike(search_term))
        print(f"🔍 LOOKUP_DEBUG: Searching by email: '{search_term}'")
    elif employee_id:
        search_term = employee_id.strip()
        search_type = "employee_id"
        conditions.append(Employee.employee_id.ilike(search_term))
        print(f"🔍 LOOKUP_DEBUG: Searching by employee_id: '{search_term}'")

    print(
        f"🔍 LOOKUP_DEBUG: Query conditions: is_active=True AND {search_type}.ilike('{search_term}')"
    )

    # Execute query
    try:
        result = await session.execute(select(Employee).where(and_(*conditions)))
        employee = result.scalar_one_or_none()

        print("🔍 LOOKUP_DEBUG: Query executed successfully")
        print(f"🔍 LOOKUP_DEBUG: Result: {employee}")

        if employee:
            print(
                f"🔍 LOOKUP_DEBUG: Found employee: {employee.employee_id} - {employee.first_name} {employee.last_name} ({employee.email})"
            )
            print(f"🔍 LOOKUP_DEBUG: Employee active status: {employee.is_active}")
        else:
            print("🔍 LOOKUP_DEBUG: No employee found matching criteria")

            # Try to find similar matches for debugging
            print("🔍 LOOKUP_DEBUG: Searching for similar matches...")
            if search_type == "email":
                # Try partial email match
                similar_result = await session.execute(
                    select(
                        Employee.employee_id,
                        Employee.email,
                        Employee.first_name,
                        Employee.last_name,
                        Employee.is_active,
                    )
                    .where(Employee.email.ilike(f"%{search_term.split('@')[0]}%"))
                    .limit(3)
                )
                similar_employees = similar_result.all()
                print(
                    f"🔍 LOOKUP_DEBUG: Found {len(similar_employees)} employees with similar email:"
                )
                for emp in similar_employees:
                    print(
                        f"🔍 LOOKUP_DEBUG:   - {emp[0]} | {emp[1]} | {emp[2]} {emp[3]} | Active: {emp[4]}"
                    )

            elif search_type == "employee_id":
                # Try partial ID match
                similar_result = await session.execute(
                    select(
                        Employee.employee_id,
                        Employee.email,
                        Employee.first_name,
                        Employee.last_name,
                        Employee.is_active,
                    )
                    .where(Employee.employee_id.ilike(f"%{search_term[-4:]}%"))  # Last 4 chars
                    .limit(3)
                )
                similar_employees = similar_result.all()
                print(f"🔍 LOOKUP_DEBUG: Found {len(similar_employees)} employees with similar ID:")
                for emp in similar_employees:
                    print(
                        f"🔍 LOOKUP_DEBUG:   - {emp[0]} | {emp[1]} | {emp[2]} {emp[3]} | Active: {emp[4]}"
                    )

    except Exception as e:
        print(f"🔍 LOOKUP_DEBUG: Database query failed: {str(e)}")
        raise HTTPException(status_code=500, detail="Database query failed")

    if not employee:
        print(f"🔍 LOOKUP_DEBUG: FINAL RESULT - Employee not found - {search_type}: {search_term}")
        raise HTTPException(status_code=404, detail="Employee not found")

    # Check access permissions
    print("🔍 LOOKUP_DEBUG: Checking access permissions...")
    if not check_employee_access(current_user, str(employee.id)):
        print(
            f"🔍 LOOKUP_DEBUG: Access denied for user {current_user.employee_id} to employee {employee.employee_id}"
        )
        raise HTTPException(status_code=403, detail="Access denied to employee data")

    print("🔍 LOOKUP_DEBUG: Access granted - returning employee data")
    return {
        "id": str(employee.id),  # UUID
        "employee_id": employee.employee_id,  # Display ID like IEIPL2708
        "full_name": employee.full_name,
        "email": employee.email,
        "job_title": employee.job_title,
        "department_id": str(employee.department_id) if employee.department_id else None,
        "is_active": employee.is_active,
        "is_hr": employee.is_hr,
        "is_manager": employee.is_manager,
    }


@router.get("/{employee_id}", response_model=dict)
async def get_employee(
    employee_id: str,
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_read_session),  # Use read replica for detail view
):
    """Get employee details by employee ID (requires authentication)"""

    result = await session.execute(
        select(Employee)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.grade),
            selectinload(Employee.base_location),
            selectinload(Employee.work_location),
            selectinload(Employee.manager_l1),
            selectinload(Employee.manager_l2),
            selectinload(Employee.hr_partner),
        )
        .where(Employee.employee_id == employee_id)
    )
    employee = result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Check access permissions
    if not check_employee_access(current_user, str(employee.id)):
        raise HTTPException(status_code=403, detail="Access denied to employee data")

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
        "department_id": (str(employee.department_id) if employee.department_id else None),
        "grade_id": str(employee.grade_id) if employee.grade_id else None,
        "base_location_id": (str(employee.base_location_id) if employee.base_location_id else None),
        "current_project_id": (
            str(employee.current_project_id) if employee.current_project_id else None
        ),
        "manager_l1_id": (str(employee.manager_l1_id) if employee.manager_l1_id else None),
        "manager_l2_id": (str(employee.manager_l2_id) if employee.manager_l2_id else None),
        "hr_partner_id": (str(employee.hr_partner_id) if employee.hr_partner_id else None),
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
        "updated_at": employee.updated_at,
    }


@router.get("/search/{query}")
async def search_employees(
    query: str,
    pagination: PaginationParams = Depends(create_pagination_params),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Search employees by name, email, or employee ID"""

    search_filter = f"%{query.lower()}%"

    # Define search conditions once for reuse
    search_conditions = and_(
        Employee.is_active == True,
        (
            Employee.first_name.ilike(search_filter)
            | Employee.last_name.ilike(search_filter)
            | Employee.email.ilike(search_filter)
            | Employee.employee_id.ilike(search_filter)
        ),
    )

    # Get total count for pagination
    count_result = await session.execute(select(func.count(Employee.id)).where(search_conditions))
    total_count = count_result.scalar()

    # Apply pagination with eager loading
    offset, limit = get_offset_limit(pagination.page, pagination.page_size)
    result = await session.execute(
        select(Employee)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.grade),
            selectinload(Employee.base_location),
            selectinload(Employee.work_location),
            selectinload(Employee.manager_l1),
            selectinload(Employee.manager_l2),
            selectinload(Employee.hr_partner),
        )
        .where(search_conditions)
        .offset(offset)
        .limit(limit)
    )

    employees = result.scalars().all()

    employee_data = [
        {
            "id": str(emp.id),
            "employee_id": emp.employee_id,
            "full_name": emp.full_name,
            "display_name": emp.display_name,
            "email": emp.email,
            "job_title": emp.job_title,
            "profile_picture_url": emp.profile_picture_url,
        }
        for emp in employees
    ]

    return create_paginated_response(
        data=employee_data,
        page=pagination.page,
        page_size=pagination.page_size,
        total_count=total_count,
    )


# Reference data endpoints
@router.get("/reference/countries")
async def list_countries(
    pagination: PaginationParams = Depends(create_pagination_params),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get list of countries for employee forms with pagination"""

    # Get total count
    count_result = await session.execute(
        select(func.count(Country.id)).where(Country.is_active == True)
    )
    total_count = count_result.scalar()

    # Apply pagination
    offset, limit = get_offset_limit(pagination.page, pagination.page_size)
    result = await session.execute(
        select(Country)
        .where(Country.is_active == True)
        .order_by(Country.name)
        .offset(offset)
        .limit(limit)
    )
    countries = result.scalars().all()

    country_data = [
        {
            "id": str(country.id),
            "name": country.name,
            "iso_code_2": country.iso_code_2,
            "iso_code_3": country.iso_code_3,
            "phone_code": country.phone_code,
            "currency_code": country.currency_code,
            "currency_symbol": country.currency_symbol,
        }
        for country in countries
    ]

    return create_paginated_response(
        data=country_data,
        page=pagination.page,
        page_size=pagination.page_size,
        total_count=total_count,
    )


@router.get("/reference/locations")
async def list_locations(
    pagination: PaginationParams = Depends(create_pagination_params),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get list of office locations for employee forms with pagination and eager loading"""

    # Get total count
    count_result = await session.execute(
        select(func.count(Location.id)).where(Location.is_active == True)
    )
    total_count = count_result.scalar()

    # Apply pagination with eager loading
    offset, limit = get_offset_limit(pagination.page, pagination.page_size)
    result = await session.execute(
        select(Location)
        .options(selectinload(Location.country))
        .where(Location.is_active == True)
        .order_by(Location.name)
        .offset(offset)
        .limit(limit)
    )
    locations = result.scalars().all()

    location_data = [
        {
            "id": str(location.id),
            "name": location.name,
            "location_code": location.location_code,
            "location_type": location.location_type,
            "city": location.city,
            "state": location.state,
            "country_id": str(location.country_id) if location.country_id else None,
            "country_name": location.country.name if location.country else None,
            "timezone": location.timezone,
        }
        for location in locations
    ]

    return create_paginated_response(
        data=location_data,
        page=pagination.page,
        page_size=pagination.page_size,
        total_count=total_count,
    )


@router.get("/reference/grades")
async def list_grades(
    pagination: PaginationParams = Depends(create_pagination_params),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get list of employee grades for employee forms with pagination"""

    # Get total count
    count_result = await session.execute(
        select(func.count(Grade.id)).where(Grade.is_active == True)
    )
    total_count = count_result.scalar()

    # Apply pagination
    offset, limit = get_offset_limit(pagination.page, pagination.page_size)
    result = await session.execute(
        select(Grade)
        .where(Grade.is_active == True)
        .order_by(Grade.sort_order, Grade.name)
        .offset(offset)
        .limit(limit)
    )
    grades = result.scalars().all()

    grade_data = [
        {
            "id": str(grade.id),
            "name": grade.name,
            "code": grade.code,
            "level": grade.level,
            "description": grade.description,
            "sort_order": grade.sort_order,
        }
        for grade in grades
    ]

    return create_paginated_response(
        data=grade_data,
        page=pagination.page,
        page_size=pagination.page_size,
        total_count=total_count,
    )


@router.get("/reference/projects")
async def list_projects(
    pagination: PaginationParams = Depends(create_pagination_params),
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get list of active projects for employee assignment with pagination"""

    # Get total count
    count_result = await session.execute(
        select(func.count(Project.id)).where(Project.is_active == True)
    )
    total_count = count_result.scalar()

    # Apply pagination
    offset, limit = get_offset_limit(pagination.page, pagination.page_size)
    result = await session.execute(
        select(Project)
        .where(Project.is_active == True)
        .order_by(Project.name)
        .offset(offset)
        .limit(limit)
    )
    projects = result.scalars().all()

    project_data = [
        {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "client_name": project.client_name,
            "status": project.status,
            "domain": project.domain,
        }
        for project in projects
    ]

    return create_paginated_response(
        data=project_data,
        page=pagination.page,
        page_size=pagination.page_size,
        total_count=total_count,
    )


@router.get("/stats/overview")
async def get_employee_stats(
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get employee statistics overview"""
    from datetime import datetime, timedelta

    # Get total active employees - USE COUNT, not loading all records
    total_result = await session.execute(
        select(func.count(Employee.id)).where(Employee.is_active == True)
    )
    total_employees = total_result.scalar()

    # Get employees by status - USE GROUP BY for aggregation
    status_result = await session.execute(
        select(Employee.status, func.count(Employee.id))
        .where(Employee.is_active == True)
        .group_by(Employee.status)
    )
    status_counts = dict(status_result.all())

    # Get new hires - USE COUNT with date filter
    ninety_days_ago = datetime.now().date() - timedelta(days=90)
    new_hires_result = await session.execute(
        select(func.count(Employee.id)).where(
            and_(Employee.is_active == True, Employee.date_joined >= ninety_days_ago)
        )
    )
    new_hires = new_hires_result.scalar()

    return {
        "total_employees": total_employees,
        "status_breakdown": status_counts,
        "new_hires_last_90_days": new_hires,
        "active_count": status_counts.get("ACTIVE", 0),
        "on_leave_count": status_counts.get("ON_LEAVE", 0),
        "probation_count": status_counts.get("PROBATION", 0),
    }


@router.post("/{employee_id}/reassign-pending-transactions")
async def reassign_pending_transactions(
    employee_id: UUID,
    current_user: Employee = Depends(require_roles(["HR_MANAGER", "ADMIN"])),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Manually trigger reassignment of pending transactions from old manager to new manager.

    This endpoint is useful when:
    - An employee's manager changes and you want to immediately reassign pending approvals
    - Fixing historical data where manager changes weren't synced properly
    - Testing the reassignment functionality

    Requires HR_MANAGER or ADMIN role.
    """
    from src.services.manager_reassignment_service import ManagerReassignmentService

    # Fetch the employee with their current and previous manager info
    result = await session.execute(
        select(Employee).where(Employee.id == employee_id)
    )
    employee = result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Get pending transaction counts before reassignment (for auditing)
    old_manager_id = employee.manager_l1_id
    new_manager_id = employee.manager_l1_id  # Current manager is the "new" manager
    fallback_used = False

    # L2 Manager Fallback: If L1 manager is null (exited), try L2 manager
    if not new_manager_id:
        if employee.manager_l2_id:
            new_manager_id = employee.manager_l2_id
            fallback_used = True
        else:
            raise HTTPException(
                status_code=400,
                detail="Employee has no L1 or L2 manager assigned. Cannot reassign transactions."
            )

    # For manual reassignment, we need to know what the old manager was
    # We'll search for pending transactions and reassign them to the current manager
    # This is useful when transactions are stuck with an exited manager

    # Get all pending transactions regardless of current approver
    # and reassign them to the current manager
    counts = {
        "regularization": 0,
        "compoff_credit": 0,
        "compoff_avail": 0,
        "leave": 0,
        "notifications": 0,
        "approvals": 0,
    }

    # Import models
    from src.models.regularization import RegularizationRequest, RegularizationStatus
    from src.models.compoff import CompoffCreditRequest, CompoffAvailRequest
    from src.models.leave import LeaveApplication, LeaveStatus
    from src.models.notification import Notification, NotificationType
    from src.models.approval import ApprovalRequest, ApprovalStatus
    from datetime import datetime

    # Reassign regularization requests
    reg_stmt = (
        update(RegularizationRequest)
        .where(
            and_(
                RegularizationRequest.employee_id == employee_id,
                RegularizationRequest.status == RegularizationStatus.PENDING,
            )
        )
        .values(
            approver_id=new_manager_id,
            updated_at=datetime.utcnow(),
        )
    )
    reg_result = await session.execute(reg_stmt)
    counts["regularization"] = reg_result.rowcount

    # Reassign comp-off credit requests
    credit_stmt = (
        update(CompoffCreditRequest)
        .where(
            and_(
                CompoffCreditRequest.employee_id == employee_id,
                CompoffCreditRequest.status == "PENDING",
            )
        )
        .values(
            approver_id=new_manager_id,
            updated_at=datetime.utcnow(),
        )
    )
    credit_result = await session.execute(credit_stmt)
    counts["compoff_credit"] = credit_result.rowcount

    # Reassign comp-off avail requests
    avail_stmt = (
        update(CompoffAvailRequest)
        .where(
            and_(
                CompoffAvailRequest.employee_id == employee_id,
                CompoffAvailRequest.status == "PENDING",
            )
        )
        .values(
            approver_id=new_manager_id,
            updated_at=datetime.utcnow(),
        )
    )
    avail_result = await session.execute(avail_stmt)
    counts["compoff_avail"] = avail_result.rowcount

    # For leaves, just update timestamp (they use employee.manager_l1_id dynamically)
    leave_stmt = (
        update(LeaveApplication)
        .where(
            and_(
                LeaveApplication.employee_id == employee_id,
                LeaveApplication.status == LeaveStatus.PENDING,
                LeaveApplication.reviewed_by_id.is_(None),
            )
        )
        .values(updated_at=datetime.utcnow())
    )
    leave_result = await session.execute(leave_stmt)
    counts["leave"] = leave_result.rowcount

    await session.commit()

    total_reassigned = sum(counts.values())

    message = f"Successfully reassigned {total_reassigned} pending transactions to "
    if fallback_used:
        message += "L2 manager (L1 manager not available)"
    else:
        message += "current manager"

    return {
        "success": True,
        "employee_id": str(employee_id),
        "new_manager_id": str(new_manager_id),
        "total_reassigned": total_reassigned,
        "fallback_to_l2": fallback_used,
        "details": counts,
        "message": message
    }


@router.get("/{employee_id}/pending-transactions-summary")
async def get_pending_transactions_summary(
    employee_id: UUID,
    current_user: Employee = Depends(get_current_active_user),
    session: AsyncSession = Depends(get_async_read_session),
):
    """
    Get summary of pending transactions for an employee.

    Useful for:
    - Checking if an employee has pending approvals before manager change
    - Auditing stuck transactions
    - Dashboard display

    Managers can see their direct reports, HR can see all, employees can see their own.
    """
    from src.models.regularization import RegularizationRequest, RegularizationStatus
    from src.models.compoff import CompoffCreditRequest, CompoffAvailRequest
    from src.models.leave import LeaveApplication, LeaveStatus

    # Permission check
    if not (current_user.is_admin or current_user.is_hr):
        # Check if it's the employee themselves or their manager
        if current_user.id != employee_id:
            # Check if current user is the manager
            emp_result = await session.execute(
                select(Employee.manager_l1_id).where(Employee.id == employee_id)
            )
            emp_data = emp_result.scalar_one_or_none()
            if emp_data != current_user.id:
                raise HTTPException(
                    status_code=403,
                    detail="You don't have permission to view this employee's pending transactions"
                )

    # Fetch employee details
    emp_result = await session.execute(
        select(Employee)
        .options(selectinload(Employee.manager_l1))
        .where(Employee.id == employee_id)
    )
    employee = emp_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Count pending transactions
    counts = {}

    # Regularization requests
    reg_count = await session.scalar(
        select(func.count(RegularizationRequest.id))
        .where(
            and_(
                RegularizationRequest.employee_id == employee_id,
                RegularizationRequest.status == RegularizationStatus.PENDING,
            )
        )
    )
    counts["regularization"] = reg_count or 0

    # CompOff credit requests
    credit_count = await session.scalar(
        select(func.count(CompoffCreditRequest.id))
        .where(
            and_(
                CompoffCreditRequest.employee_id == employee_id,
                CompoffCreditRequest.status == "PENDING",
            )
        )
    )
    counts["compoff_credit"] = credit_count or 0

    # CompOff avail requests
    avail_count = await session.scalar(
        select(func.count(CompoffAvailRequest.id))
        .where(
            and_(
                CompoffAvailRequest.employee_id == employee_id,
                CompoffAvailRequest.status == "PENDING",
            )
        )
    )
    counts["compoff_avail"] = avail_count or 0

    # Leave applications
    leave_count = await session.scalar(
        select(func.count(LeaveApplication.id))
        .where(
            and_(
                LeaveApplication.employee_id == employee_id,
                LeaveApplication.status == LeaveStatus.PENDING,
                LeaveApplication.reviewed_by_id.is_(None),
            )
        )
    )
    counts["leave"] = leave_count or 0

    total_pending = sum(counts.values())

    return {
        "employee_id": str(employee_id),
        "employee_name": employee.full_name,
        "current_manager_id": str(employee.manager_l1_id) if employee.manager_l1_id else None,
        "current_manager_name": employee.manager_l1.full_name if employee.manager_l1 else None,
        "total_pending": total_pending,
        "breakdown": counts,
    }
