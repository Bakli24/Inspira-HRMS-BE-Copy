"""Employee management routes for admin portal"""

from datetime import datetime
from uuid import UUID

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.core.enums import AuditActionEnum, EmployeeStatusEnum, ModuleEnum
from src.core.logging_config import get_logger
from src.db.database import get_async_read_session, get_async_session
from src.models.departments import Department
from src.models.employee import Employee, EmployeeRole
from src.models.location import Location
from src.models.project import Project
from src.models.rbac import Role
from src.services.audit_service import AuditService

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")
logger = get_logger(__name__)


class SetPasswordRequest(BaseModel):
    """Request model for setting employee password"""
    password: str = Field(..., min_length=8, max_length=128, description="New password for the employee")


async def sync_employee_role_flags(employee: Employee, db: AsyncSession):
    """Sync employee boolean flags based on assigned roles"""
    from src.core.enums import RoleTypeEnum

    # Get all active roles for the employee
    result = await db.execute(
        select(Role)
        .join(EmployeeRole)
        .where(EmployeeRole.employee_id == employee.id)
        .where(EmployeeRole.is_active == True)
        .where(Role.is_active == True)
    )
    active_roles = result.scalars().all()

    # Reset all flags
    employee.is_hr = False
    employee.is_admin = False
    employee.is_manager = False

    # Set flags based on assigned roles
    for role in active_roles:
        if role.role_type in [RoleTypeEnum.HR, RoleTypeEnum.HR_MANAGER]:
            employee.is_hr = True
        if role.role_type in [RoleTypeEnum.ADMIN, RoleTypeEnum.SUPER_ADMIN]:
            employee.is_admin = True
        if role.role_type in [
            RoleTypeEnum.MANAGER,
            RoleTypeEnum.DEPARTMENT_HEAD,
            RoleTypeEnum.TEAM_LEAD,
            RoleTypeEnum.HR_MANAGER,
        ]:
            employee.is_manager = True

    db.add(employee)


@router.get("", response_class=HTMLResponse)
async def employees_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),  # Use read replica for list operation
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    status: str = Query("", description="Filter by status"),
    department_id: str = Query("", description="Filter by department"),
):
    """List all employees with pagination and search"""

    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)

    # Build base query with eager loading
    query = select(Employee).options(
        selectinload(Employee.department),
        selectinload(Employee.grade),
        selectinload(Employee.base_location),
        selectinload(Employee.work_location),
        selectinload(Employee.legal_employer),
        selectinload(Employee.manager_l1),
    )

    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        query = query.where(
            or_(
                Employee.first_name.ilike(search_filter),
                Employee.last_name.ilike(search_filter),
                Employee.email.ilike(search_filter),
                Employee.employee_id.ilike(search_filter),
                Employee.employee_number.ilike(search_filter),
                Employee.job_title.ilike(search_filter),
            )
        )

    # Apply status filter
    if status:
        try:
            status_enum = EmployeeStatusEnum(status.upper())
            query = query.where(Employee.status == status_enum)
        except ValueError:
            pass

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

    # Fetch roles for each employee in a single query
    employee_ids = [emp.id for emp in employees]
    roles_query = (
        select(EmployeeRole.employee_id, Role)
        .join(Role, Role.id == EmployeeRole.role_id)
        .where(EmployeeRole.employee_id.in_(employee_ids))
        .where(EmployeeRole.is_active == True)
        .where(Role.is_active == True)
        .order_by(Role.display_name)
    )
    roles_result = await db.execute(roles_query)

    # Group roles by employee
    employee_roles_map = {}
    for emp_id, role in roles_result:
        if emp_id not in employee_roles_map:
            employee_roles_map[emp_id] = []
        employee_roles_map[emp_id].append(role)

    # Combine employees with their roles
    employees_with_roles = []
    for employee in employees:
        employees_with_roles.append(
            {"employee": employee, "roles": employee_roles_map.get(employee.id, [])}
        )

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
        "employees/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "employees",
            "employees": employees,
            "employees_with_roles": employees_with_roles,
            "departments": departments,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_status": status,
            "current_department_id": department_id,
        },
    )


@router.get("/{employee_id}", response_class=HTMLResponse)
async def employee_detail(
    employee_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),  # Use read replica for detail view
):
    """View detailed information about a specific employee"""

    # Get employee with all related data in one query
    employee_result = await db.execute(
        select(Employee)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.grade),
            selectinload(Employee.base_location).selectinload(Location.country),
            selectinload(Employee.work_location).selectinload(Location.country),
            selectinload(Employee.legal_employer),
            selectinload(Employee.manager_l1),
        )
        .where(Employee.id == employee_id)
    )
    employee = employee_result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Get employee roles
    roles_result = await db.execute(
        select(Role, EmployeeRole.assigned_at, EmployeeRole.is_active)
        .join(EmployeeRole, Role.id == EmployeeRole.role_id)
        .where(EmployeeRole.employee_id == employee.id)
        .order_by(Role.display_name)
    )
    employee_roles = roles_result.all()

    # Get projects if employee has any
    projects = []
    if employee.current_project_id:
        projects_result = await db.execute(
            select(Project).where(Project.id.in_(employee.current_project_id))
        )
        projects = projects_result.scalars().all()

    # Prepare data for template
    employee_data = {
        "id": str(employee.id),
        "employee_id": employee.employee_id,
        "full_name": employee.full_name,
        "display_name": employee.display_name,
        "email": employee.email,
        "phone": employee.phone,
        "mobile": employee.mobile,
        "title": employee.title,
        "job_title": employee.job_title,
        "date_joined": employee.date_joined,
        "employment_type": (
            employee.employment_type.value if employee.employment_type else "UNKNOWN"
        ),
        "status": employee.status.value if employee.status else "UNKNOWN",
        "gender": employee.gender.value if employee.gender else None,
        "nationality": employee.nationality,
        "date_of_birth": employee.date_of_birth,
        "marital_status": employee.marital_status.value if employee.marital_status else None,
        "is_active": employee.is_active,
        "is_admin": employee.is_admin,
        "is_hr": employee.is_hr,
        "is_manager": employee.is_manager,
        "is_system_user": employee.is_system_user,
        "last_login": employee.last_login,
        "years_of_service": employee.years_of_service,
        "is_new_hire": employee.is_new_hire,
        "permission_level": employee.permission_level,
        "emergency_contact_name": employee.emergency_contact_name,
        "emergency_contact_phone": employee.emergency_contact_phone,
        "emergency_contact_relation": employee.emergency_contact_relation,
        "created_at": employee.created_at,
    }

    # Prepare roles data
    roles_data = [
        {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "role_type": role.role_type.value if role.role_type else "UNKNOWN",
            "assigned_at": assigned_at,
            "is_active": is_active,
        }
        for role, assigned_at, is_active in employee_roles
    ]

    # Prepare related entities data
    department_data = None
    if employee.department:
        department_data = {
            "id": str(employee.department.id),
            "name": employee.department.name,
            "code": employee.department.code,
            "description": employee.department.description,
        }

    base_location_data = None
    if employee.base_location:
        base_location_data = {
            "id": str(employee.base_location.id),
            "name": employee.base_location.name,
            "location_code": employee.base_location.location_code,
            "city": employee.base_location.city,
            "country": (
                employee.base_location.country.name if employee.base_location.country else "Unknown"
            ),
        }

    work_location_data = None
    if employee.work_location:
        work_location_data = {
            "id": str(employee.work_location.id),
            "name": employee.work_location.name,
            "location_code": employee.work_location.location_code,
            "city": employee.work_location.city,
            "country": (
                employee.work_location.country.name if employee.work_location.country else "Unknown"
            ),
        }

    projects_data = [
        {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "status": project.status.value if project.status else "UNKNOWN",
        }
        for project in projects
    ]

    manager_data = None
    if employee.manager_l1:
        manager_data = {
            "id": str(employee.manager_l1.id),
            "employee_id": employee.manager_l1.employee_id,
            "full_name": employee.manager_l1.full_name,
            "email": employee.manager_l1.email,
            "job_title": employee.manager_l1.job_title,
        }

    return templates.TemplateResponse(
        "employees/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "employees",
            "employee": employee_data,
            "roles": roles_data,
            "department": department_data,
            "base_location": base_location_data,
            "work_location": work_location_data,
            "grade": (
                {"name": employee.grade.name, "code": employee.grade.code}
                if employee.grade
                else None
            ),
            "legal_employer": (
                {"name": employee.legal_employer.name} if employee.legal_employer else None
            ),
            "project": projects_data[0] if projects_data else None,
            "projects": projects_data,
            "manager": manager_data,
        },
    )


# Role assignment endpoints
@router.get("/{employee_id}/available-roles")
async def get_available_roles(
    employee_id: str,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),
):
    """Get available roles that can be assigned to an employee"""
    try:
        # Verify employee exists
        employee = await db.get(Employee, employee_id)
        if not employee:
            raise HTTPException(status_code=404, detail="Employee not found")

        # Get all active roles
        all_roles_result = await db.execute(
            select(Role).where(Role.is_active == True).order_by(Role.display_name)
        )
        all_roles = all_roles_result.scalars().all()

        # Get roles already assigned to this employee
        assigned_roles_result = await db.execute(
            select(Role.id)
            .join(EmployeeRole, Role.id == EmployeeRole.role_id)
            .where(EmployeeRole.employee_id == employee_id)
            .where(EmployeeRole.is_active == True)
        )
        assigned_role_ids = {str(row[0]) for row in assigned_roles_result.all()}

        # Filter out already assigned roles
        available_roles = []
        for role in all_roles:
            if str(role.id) not in assigned_role_ids:
                available_roles.append(
                    {
                        "id": str(role.id),
                        "name": role.name,
                        "display_name": role.display_name,
                        "description": role.description,
                        "role_type": role.role_type.value if role.role_type else "UNKNOWN",
                    }
                )

        return JSONResponse(
            content={
                "success": True,
                "available_roles": available_roles,
                "total": len(available_roles),
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting available roles: {e}")
        raise HTTPException(status_code=500, detail="Failed to get available roles")


@router.post("/{employee_id}/roles/{role_id}/assign")
async def assign_role_to_employee(
    employee_id: str,
    role_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Assign a role to an employee"""
    try:
        # Verify employee and role exist
        employee = await db.get(Employee, employee_id)
        if not employee:
            raise HTTPException(status_code=404, detail="Employee not found")

        role = await db.get(Role, role_id)
        if not role:
            raise HTTPException(status_code=404, detail="Role not found")

        # Check if role is already assigned
        existing_assignment = await db.execute(
            select(EmployeeRole)
            .where(EmployeeRole.employee_id == employee_id)
            .where(EmployeeRole.role_id == role_id)
        )
        existing = existing_assignment.scalar_one_or_none()

        if existing:
            if existing.is_active:
                return JSONResponse(
                    status_code=400,
                    content={
                        "success": False,
                        "message": f"Role '{role.display_name}' is already assigned",
                    },
                )
            else:
                # Reactivate existing assignment
                existing.is_active = True
                existing.assigned_at = datetime.utcnow()
                existing.assigned_by = current_user.id
        else:
            # Create new assignment
            new_assignment = EmployeeRole(
                employee_id=employee_id,
                role_id=role_id,
                assigned_at=datetime.utcnow(),
                assigned_by=current_user.id,
                is_active=True,
            )
            db.add(new_assignment)

        # Sync employee flags
        await sync_employee_role_flags(employee, db)

        # Audit role assignment
        await AuditService.log_data_access(
            db=db,
            employee_id=str(current_user.id),
            action=AuditActionEnum.CREATE,
            resource_type="employee_role",
            resource_id=f"{employee_id}_{role_id}",
            module=ModuleEnum.USER_MANAGEMENT,
            request=request,
            details={
                "action": "role_assigned",
                "target_employee": employee.full_name,
                "target_employee_id": employee_id,
                "role_name": role.display_name,
                "role_id": role_id,
                "assigned_by": current_user.full_name,
            },
        )

        await db.commit()

        return JSONResponse(
            content={
                "success": True,
                "message": f"Role '{role.display_name}' successfully assigned",
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error assigning role: {e}")
        raise HTTPException(status_code=500, detail="Failed to assign role")


@router.delete("/{employee_id}/roles/{role_id}/revoke")
async def revoke_role_from_employee(
    employee_id: str,
    role_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Revoke a role from an employee"""
    try:
        # Verify employee and role exist
        employee = await db.get(Employee, employee_id)
        if not employee:
            raise HTTPException(status_code=404, detail="Employee not found")

        role = await db.get(Role, role_id)
        if not role:
            raise HTTPException(status_code=404, detail="Role not found")

        # Find the role assignment
        assignment_result = await db.execute(
            select(EmployeeRole)
            .where(EmployeeRole.employee_id == employee_id)
            .where(EmployeeRole.role_id == role_id)
            .where(EmployeeRole.is_active == True)
        )
        assignment = assignment_result.scalar_one_or_none()

        if not assignment:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "message": f"Role '{role.display_name}' is not assigned",
                },
            )

        # Deactivate the assignment
        assignment.is_active = False
        assignment.revoked_at = datetime.utcnow()
        assignment.revoked_by = current_user.id

        # Sync employee flags
        await sync_employee_role_flags(employee, db)

        # Audit role revocation
        await AuditService.log_data_access(
            db=db,
            employee_id=str(current_user.id),
            action=AuditActionEnum.DELETE,
            resource_type="employee_role",
            resource_id=f"{employee_id}_{role_id}",
            module=ModuleEnum.USER_MANAGEMENT,
            request=request,
            details={
                "action": "role_revoked",
                "target_employee": employee.full_name,
                "target_employee_id": employee_id,
                "role_name": role.display_name,
                "role_id": role_id,
                "revoked_by": current_user.full_name,
            },
        )

        await db.commit()

        return JSONResponse(
            content={
                "success": True,
                "message": f"Role '{role.display_name}' successfully revoked",
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error revoking role: {e}")
        raise HTTPException(status_code=500, detail="Failed to revoke role")


@router.post("/{employee_id}/set-password")
async def set_employee_password(
    employee_id: str,
    password_data: SetPasswordRequest,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Set password for an employee"""
    try:
        # Verify employee exists
        employee = await db.get(Employee, employee_id)
        if not employee:
            raise HTTPException(status_code=404, detail="Employee not found")

        # Hash the new password
        password_hash = bcrypt.hashpw(password_data.password.encode(), bcrypt.gensalt()).decode()

        # Update employee password
        employee.password_hash = password_hash
        employee.is_password_set = True
        employee.password_reset_token = None
        employee.password_reset_expires = None

        # Audit password change
        await AuditService.log_data_access(
            db=db,
            employee_id=str(current_user.id),
            action=AuditActionEnum.UPDATE,
            resource_type="employee_password",
            resource_id=employee_id,
            module=ModuleEnum.USER_MANAGEMENT,
            request=request,
            details={
                "action": "password_set",
                "target_employee": employee.full_name,
                "target_employee_id": employee_id,
                "set_by": current_user.full_name,
                "timestamp": datetime.utcnow().isoformat(),
            },
        )

        await db.commit()

        logger.info(f"Password set for employee {employee.full_name} ({employee_id}) by admin {current_user.full_name}")

        return JSONResponse(
            content={
                "success": True,
                "message": f"Password successfully set for {employee.full_name}",
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error setting employee password: {e}")
        raise HTTPException(status_code=500, detail="Failed to set password") from e
