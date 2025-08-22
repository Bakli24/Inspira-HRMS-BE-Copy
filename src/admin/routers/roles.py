"""Roles and permissions management routes for admin portal"""

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.db.database import get_async_session
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role, Permission, RolePermission

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("", response_class=HTMLResponse)
async def roles_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """List all roles and permissions"""
    
    # Get all roles with counts using optimized query
    roles_query = (
        select(
            Role,
            func.count(func.distinct(EmployeeRole.employee_id)).label("employee_count"),
            func.count(func.distinct(RolePermission.permission_id)).label("permission_count")
        )
        .outerjoin(EmployeeRole, (EmployeeRole.role_id == Role.id) & (EmployeeRole.is_active == True))
        .outerjoin(RolePermission, (RolePermission.role_id == Role.id) & (RolePermission.is_granted == True))
        .where(Role.is_active == True)
        .group_by(Role.id)
        .order_by(Role.created_at.desc())
    )
    
    roles_result = await db.execute(roles_query)
    roles_with_counts = roles_result.all()
    
    # Get all permissions
    permissions_result = await db.execute(
        select(Permission)
        .where(Permission.is_active == True)
        .order_by(Permission.module, Permission.action)
    )
    permissions = permissions_result.scalars().all()
    
    # Prepare roles data
    roles_data = []
    for role, employee_count, permission_count in roles_with_counts:
        role_data = {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "description": role.description,
            "role_type": role.role_type.value if role.role_type else "UNKNOWN",
            "is_system_role": role.is_system_role,
            "is_active": role.is_active,
            "employee_count": employee_count or 0,
            "permission_count": permission_count or 0,
            "created_at": role.created_at,
        }
        roles_data.append(role_data)
    
    # Prepare permissions data
    permissions_data = []
    for permission in permissions:
        perm_data = {
            "id": str(permission.id),
            "name": permission.name,
            "display_name": permission.display_name,
            "description": permission.description,
            "module": permission.module.value if permission.module else "UNKNOWN",
            "action": permission.action.value if permission.action else "UNKNOWN",
            "scope": permission.scope.value if permission.scope else "UNKNOWN",
            "is_system_permission": permission.is_system_permission,
            "is_active": permission.is_active,
        }
        permissions_data.append(perm_data)

    return templates.TemplateResponse(
        "roles/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "roles",
            "roles": roles_data,
            "permissions": permissions_data,
        },
    )


@router.get("/{role_id}", response_class=HTMLResponse)
async def role_detail(
    role_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed information about a specific role"""
    
    # Get the role
    role_result = await db.execute(select(Role).where(Role.id == role_id))
    role = role_result.scalar_one_or_none()

    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    # Get role permissions
    permissions_result = await db.execute(
        select(Permission, RolePermission.is_granted)
        .join(RolePermission, Permission.id == RolePermission.permission_id)
        .where(RolePermission.role_id == role.id)
        .order_by(Permission.module, Permission.action)
    )
    role_permissions = permissions_result.all()

    # Get employees with this role
    employees_result = await db.execute(
        select(Employee, EmployeeRole.assigned_at, EmployeeRole.is_active)
        .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
        .where(EmployeeRole.role_id == role.id)
        .order_by(Employee.first_name, Employee.last_name)
    )
    role_employees = employees_result.all()

    # Prepare role data
    role_data = {
        "id": str(role.id),
        "name": role.name,
        "display_name": role.display_name,
        "description": role.description,
        "role_type": role.role_type.value if role.role_type else "UNKNOWN",
        "is_system_role": role.is_system_role,
        "is_active": role.is_active,
        "created_at": role.created_at,
    }

    # Prepare permissions data
    permissions_data = []
    for permission, is_granted in role_permissions:
        perm_data = {
            "id": str(permission.id),
            "name": permission.name,
            "display_name": permission.display_name,
            "description": permission.description,
            "module": permission.module.value if permission.module else "UNKNOWN",
            "action": permission.action.value if permission.action else "UNKNOWN",
            "scope": permission.scope.value if permission.scope else "UNKNOWN",
            "is_granted": is_granted,
        }
        permissions_data.append(perm_data)

    # Prepare employees data
    employees_data = []
    for employee, assigned_at, is_active in role_employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "assigned_at": assigned_at,
            "is_active": is_active,
        }
        employees_data.append(emp_data)

    return templates.TemplateResponse(
        "roles/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "roles",
            "role": role_data,
            "permissions": permissions_data,
            "employees": employees_data,
        },
    )


@router.get("/permissions/{permission_id}", response_class=HTMLResponse)
async def permission_detail(
    permission_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed information about a specific permission"""
    
    # Get the permission
    permission_result = await db.execute(
        select(Permission).where(Permission.id == permission_id)
    )
    permission = permission_result.scalar_one_or_none()

    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")

    # Get roles that have this permission
    roles_result = await db.execute(
        select(Role, RolePermission.is_granted)
        .join(RolePermission, Role.id == RolePermission.role_id)
        .where(RolePermission.permission_id == permission.id)
        .order_by(Role.display_name)
    )
    permission_roles = roles_result.all()

    # Prepare permission data
    permission_data = {
        "id": str(permission.id),
        "name": permission.name,
        "display_name": permission.display_name,
        "description": permission.description,
        "module": permission.module.value if permission.module else "UNKNOWN",
        "action": permission.action.value if permission.action else "UNKNOWN",
        "scope": permission.scope.value if permission.scope else "UNKNOWN",
        "is_system_permission": permission.is_system_permission,
        "is_active": permission.is_active,
        "created_at": permission.created_at,
    }

    # Prepare roles data
    roles_data = []
    for role, is_granted in permission_roles:
        role_data = {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "role_type": role.role_type.value if role.role_type else "UNKNOWN",
            "is_granted": is_granted,
            "is_active": role.is_active,
        }
        roles_data.append(role_data)

    return templates.TemplateResponse(
        "permissions/detail.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "roles",
            "permission": permission_data,
            "roles": roles_data,
        },
    )
