"""Roles and Permissions API endpoints"""

from fastapi import APIRouter, HTTPException, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from typing import List, Optional
from uuid import UUID

from src.db.database import get_async_session
from src.models.rbac import Role, Permission, RolePermission, Department
from src.models.employee import Employee, EmployeeRole
from src.core.enums import ModuleEnum, PermissionLevelEnum, PermissionScopeEnum, RoleTypeEnum
from src.api.v1.dependencies.auth import (
    get_current_user, 
    get_current_admin_user, 
    get_current_hr_user
)

router = APIRouter(prefix="/rbac", tags=["roles-permissions"])


# Roles Endpoints
@router.get("/roles", response_model=List[dict])
async def list_roles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    role_type: Optional[RoleTypeEnum] = None,
    is_active: bool = Query(True),
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """List all roles with filtering and pagination"""
    
    query = select(Role)
    
    # Apply filters
    filters = [Role.is_active == is_active]
    if role_type:
        filters.append(Role.role_type == role_type)
    
    query = query.where(and_(*filters))
    
    # Apply pagination
    query = query.offset(skip).limit(limit).order_by(Role.created_at.desc())
    
    result = await session.execute(query)
    roles = result.scalars().all()
    
    return [
        {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "description": role.description,
            "role_type": role.role_type,
            "parent_role_id": str(role.parent_role_id) if role.parent_role_id else None,
            "is_system_role": role.is_system_role,
            "is_active": role.is_active,
            "created_at": role.created_at,
            "employee_count": len(role.employees)
        }
        for role in roles
    ]


@router.get("/roles/{role_id}", response_model=dict)
async def get_role(
    role_id: UUID,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get role details by ID"""
    
    result = await session.execute(
        select(Role).where(Role.id == role_id)
    )
    role = result.scalar_one_or_none()
    
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    
    # Get role permissions
    permissions_result = await session.execute(
        select(RolePermission, Permission)
        .join(Permission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role_id, RolePermission.is_active == True)
    )
    
    permissions = [
        {
            "id": str(perm.id),
            "name": perm.name,
            "display_name": perm.display_name,
            "module": perm.module,
            "action": perm.action,
            "scope": perm.scope,
            "is_granted": role_perm.is_granted,
            "is_inherited": role_perm.is_inherited
        }
        for role_perm, perm in permissions_result.all()
    ]
    
    return {
        "id": str(role.id),
        "name": role.name,
        "display_name": role.display_name,
        "description": role.description,
        "role_type": role.role_type,
        "parent_role_id": str(role.parent_role_id) if role.parent_role_id else None,
        "is_system_role": role.is_system_role,
        "is_active": role.is_active,
        "created_at": role.created_at,
        "permissions": permissions,
        "employees": [
            {
                "id": str(emp.id),
                "full_name": emp.full_name,
                "email": emp.email,
                "job_title": emp.job_title
            }
            for emp in role.employees
        ]
    }


@router.post("/roles", response_model=dict)
async def create_role(
    name: str,
    display_name: str,
    description: Optional[str] = None,
    role_type: RoleTypeEnum = RoleTypeEnum.CUSTOM,
    parent_role_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Create a new role"""
    
    # Check if role name already exists
    existing_role = await session.execute(
        select(Role).where(Role.name == name)
    )
    if existing_role.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Role name already exists")
    
    # Create new role
    new_role = Role(
        name=name,
        display_name=display_name,
        description=description,
        role_type=role_type,
        parent_role_id=parent_role_id,
        is_system_role=False,
        created_by=current_user.id
    )
    
    session.add(new_role)
    await session.commit()
    await session.refresh(new_role)
    
    return {
        "id": str(new_role.id),
        "name": new_role.name,
        "display_name": new_role.display_name,
        "description": new_role.description,
        "role_type": new_role.role_type,
        "parent_role_id": str(new_role.parent_role_id) if new_role.parent_role_id else None,
        "is_system_role": new_role.is_system_role,
        "is_active": new_role.is_active,
        "created_at": new_role.created_at
    }


# Permissions Endpoints
@router.get("/permissions", response_model=List[dict])
async def list_permissions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    module: Optional[ModuleEnum] = None,
    action: Optional[PermissionLevelEnum] = None,
    scope: Optional[PermissionScopeEnum] = None,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """List all permissions with filtering"""
    
    query = select(Permission)
    
    # Apply filters
    filters = [Permission.is_active == True]
    if module:
        filters.append(Permission.module == module)
    if action:
        filters.append(Permission.action == action)
    if scope:
        filters.append(Permission.scope == scope)
    
    query = query.where(and_(*filters))
    
    # Apply pagination
    query = query.offset(skip).limit(limit).order_by(Permission.module, Permission.action)
    
    result = await session.execute(query)
    permissions = result.scalars().all()
    
    return [
        {
            "id": str(perm.id),
            "name": perm.name,
            "display_name": perm.display_name,
            "description": perm.description,
            "module": perm.module,
            "action": perm.action,
            "scope": perm.scope,
            "resource_type": perm.resource_type,
            "resource_id": perm.resource_id,
            "is_system_permission": perm.is_system_permission,
            "created_at": perm.created_at
        }
        for perm in permissions
    ]


@router.get("/permissions/{permission_id}", response_model=dict)
async def get_permission(
    permission_id: UUID,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get permission details by ID"""
    
    result = await session.execute(
        select(Permission).where(Permission.id == permission_id)
    )
    permission = result.scalar_one_or_none()
    
    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")
    
    return {
        "id": str(permission.id),
        "name": permission.name,
        "display_name": permission.display_name,
        "description": permission.description,
        "module": permission.module,
        "action": permission.action,
        "scope": permission.scope,
        "resource_type": permission.resource_type,
        "resource_id": permission.resource_id,
        "is_system_permission": permission.is_system_permission,
        "is_active": permission.is_active,
        "created_at": permission.created_at
    }


# Role-Permission Assignment Endpoints
@router.post("/roles/{role_id}/permissions/{permission_id}")
async def assign_permission_to_role(
    role_id: UUID,
    permission_id: UUID,
    is_granted: bool = True,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Assign a permission to a role"""
    
    # Check if role and permission exist
    role = await session.get(Role, role_id)
    permission = await session.get(Permission, permission_id)
    
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")
    
    # Check if assignment already exists
    existing = await session.execute(
        select(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id
        )
    )
    
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Permission already assigned to role")
    
    # Create assignment
    role_permission = RolePermission(
        role_id=role_id,
        permission_id=permission_id,
        is_granted=is_granted,
        created_by=current_user.id
    )
    
    session.add(role_permission)
    await session.commit()
    
    return {"message": "Permission assigned to role successfully"}


@router.delete("/roles/{role_id}/permissions/{permission_id}")
async def remove_permission_from_role(
    role_id: UUID,
    permission_id: UUID,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Remove a permission from a role"""
    
    # Find the role-permission assignment
    result = await session.execute(
        select(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id
        )
    )
    role_permission = result.scalar_one_or_none()
    
    if not role_permission:
        raise HTTPException(status_code=404, detail="Permission assignment not found")
    
    await session.delete(role_permission)
    await session.commit()
    
    return {"message": "Permission removed from role successfully"}


# Employee Role Assignment Endpoints
@router.get("/employees/{employee_id}/roles", response_model=List[dict])
async def get_employee_roles(
    employee_id: UUID,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get all roles assigned to an employee"""
    
    result = await session.execute(
        select(EmployeeRole, Role)
        .join(Role, EmployeeRole.role_id == Role.id)
        .where(EmployeeRole.employee_id == employee_id, EmployeeRole.is_active == True)
    )
    
    employee_roles = [
        {
            "id": str(emp_role.id),
            "role": {
                "id": str(role.id),
                "name": role.name,
                "display_name": role.display_name,
                "role_type": role.role_type
            },
            "assigned_at": emp_role.assigned_at,
            "assigned_by": str(emp_role.assigned_by) if emp_role.assigned_by else None,
            "context": emp_role.context,
            "is_primary": emp_role.is_primary
        }
        for emp_role, role in result.all()
    ]
    
    return employee_roles


@router.post("/employees/{employee_id}/roles/{role_id}")
async def assign_role_to_employee(
    employee_id: UUID,
    role_id: UUID,
    is_primary: bool = False,
    context: Optional[str] = None,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Assign a role to an employee"""
    
    # Check if employee and role exist
    employee = await session.get(Employee, employee_id)
    role = await session.get(Role, role_id)
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    
    # Check if assignment already exists
    existing = await session.execute(
        select(EmployeeRole).where(
            EmployeeRole.employee_id == employee_id,
            EmployeeRole.role_id == role_id,
            EmployeeRole.is_active == True
        )
    )
    
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Role already assigned to employee")
    
    # Create assignment
    employee_role = EmployeeRole(
        employee_id=employee_id,
        role_id=role_id,
        is_primary=is_primary,
        context=context,
        assigned_by=current_user.id
    )
    
    session.add(employee_role)
    await session.commit()
    
    return {"message": "Role assigned to employee successfully"}


# Statistics and Summary Endpoints
@router.get("/stats/overview")
async def get_rbac_stats(
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session)
):
    """Get RBAC system statistics"""
    
    # Count roles
    roles_count = await session.scalar(
        select(func.count(Role.id)).where(Role.is_active == True)
    )
    
    # Count permissions
    permissions_count = await session.scalar(
        select(func.count(Permission.id)).where(Permission.is_active == True)
    )
    
    # Count active role assignments
    role_assignments_count = await session.scalar(
        select(func.count(EmployeeRole.id)).where(EmployeeRole.is_active == True)
    )
    
    # Count employees with roles
    employees_with_roles = await session.scalar(
        select(func.count(func.distinct(EmployeeRole.employee_id)))
        .where(EmployeeRole.is_active == True)
    )
    
    return {
        "total_roles": roles_count,
        "total_permissions": permissions_count,
        "total_role_assignments": role_assignments_count,
        "employees_with_roles": employees_with_roles,
        "system_roles": await session.scalar(
            select(func.count(Role.id)).where(Role.is_system_role == True, Role.is_active == True)
        ),
        "custom_roles": await session.scalar(
            select(func.count(Role.id)).where(Role.is_system_role == False, Role.is_active == True)
        )
    }