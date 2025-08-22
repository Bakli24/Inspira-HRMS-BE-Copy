"""Roles and Permissions API endpoints"""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.dependencies.auth import (
    get_current_admin_user,
    get_current_hr_user,
)
from src.core.enums import (
    ModuleEnum,
    PermissionLevelEnum,
    PermissionScopeEnum,
    RoleTypeEnum,
)
from src.db.database import get_async_session
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Permission, Role, RolePermission
from src.utils.response_handler import handle_db_transaction, APIResponse, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/rbac", tags=["roles-permissions"])


# Helper Functions
async def _sync_employee_role_flags(
    session: AsyncSession, employee: Employee, role: Role
):
    """Sync employee boolean flags based on role assignments - additive approach"""

    # Comprehensive role name to boolean flags mapping
    role_name = role.name.lower()

    # HR roles
    if role_name in ["hr_manager", "hr_head", "hr_director"]:
        employee.is_hr = True
        employee.is_manager = True
    elif role_name in ["hr", "hr_user", "hr_assistant"]:
        employee.is_hr = True

    # Management roles
    elif role_name in ["manager", "team_lead", "project_manager", "department_head"]:
        employee.is_manager = True

    # Admin roles
    elif role_name in ["admin", "super_admin", "system_admin"]:
        employee.is_admin = True

    # Finance roles
    elif role_name in ["finance_manager", "finance", "accountant", "finance_head"]:
        employee.is_finance = True
        if "manager" in role_name or "head" in role_name:
            employee.is_manager = True

    # Combination roles
    elif role_name in ["ceo", "cto", "cfo", "director"]:
        employee.is_admin = True
        employee.is_manager = True
        if "cfo" in role_name:
            employee.is_finance = True

    # Add to session for update
    session.add(employee)


async def _sync_all_employee_role_flags(session: AsyncSession, employee: Employee):
    """Sync all boolean flags based on current active role assignments"""

    # Reset all role-related flags first
    employee.is_hr = False
    employee.is_manager = False
    employee.is_admin = False
    employee.is_finance = False  # Finance access flag

    # Get all active roles for the employee
    result = await session.execute(
        select(Role)
        .join(EmployeeRole, Role.id == EmployeeRole.role_id)
        .where(
            EmployeeRole.employee_id == employee.id,
            EmployeeRole.is_active == True,
            Role.is_active == True,
        )
    )

    roles = result.scalars().all()

    # Comprehensive role-to-flag mapping
    for role in roles:
        role_name = role.name.lower()

        # HR roles
        if role_name in ["hr_manager", "hr_head", "hr_director"]:
            employee.is_hr = True
            employee.is_manager = True
        elif role_name in ["hr", "hr_user", "hr_assistant"]:
            employee.is_hr = True

        # Management roles
        elif role_name in [
            "manager",
            "team_lead",
            "project_manager",
            "department_head",
        ]:
            employee.is_manager = True

        # Admin roles
        elif role_name in ["admin", "super_admin", "system_admin"]:
            employee.is_admin = True

        # Finance roles
        elif role_name in ["finance_manager", "finance", "accountant", "finance_head"]:
            employee.is_finance = True
            if "manager" in role_name or "head" in role_name:
                employee.is_manager = True

        # Combination roles
        elif role_name in ["ceo", "cto", "cfo", "director"]:
            employee.is_admin = True
            employee.is_manager = True
            if "cfo" in role_name:
                employee.is_finance = True

    session.add(employee)


# Roles Endpoints
@router.get("/roles")
@handle_service_errors
async def list_roles(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    role_type: RoleTypeEnum | None = None,
    is_active: bool = Query(True),
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
):
    """List all roles with filtering and pagination"""
    
    # Add validation
    validate.validate_positive_number(skip, "Skip")
    validate.validate_positive_number(limit, "Limit")
    validate.validate_number_range(limit, min_value=1, max_value=1000, field_name="Limit")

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
    
    # Get total count for pagination
    count_query = select(func.count(Role.id)).where(and_(*filters))
    total_count = await session.scalar(count_query)

    role_data = [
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
            "employee_count": len(role.employees),
        }
        for role in roles
    ]
    
    return APIResponse.paginated(
        data=role_data,
        total=total_count,
        page=skip // limit + 1,
        size=limit
    )


@router.get("/roles/{role_id}")
@handle_service_errors
async def get_role(
    role_id: UUID,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get role details by ID"""
    
    # Add validation
    role_id = validate.validate_uuid(role_id, "Role ID")

    result = await session.execute(select(Role).where(Role.id == role_id))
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
            "is_inherited": role_perm.is_inherited,
        }
        for role_perm, perm in permissions_result.all()
    ]

    role_data = {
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
                "job_title": emp.job_title,
            }
            for emp in role.employees
        ],
    }
    
    return APIResponse.success(data=role_data, message="Role retrieved successfully")


@router.post("/roles", response_model=dict)
@handle_db_transaction(commit_transaction=True, success_message="Role created successfully")
async def create_role(
    name: str,
    display_name: str,
    description: str | None = None,
    role_type: RoleTypeEnum = RoleTypeEnum.CUSTOM,
    parent_role_id: UUID | None = None,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new role"""
    
    # Add validation
    validate.validate_required_field(name, "Role Name")
    validate.validate_required_field(display_name, "Display Name")
    validate.validate_string_length(name, min_length=2, max_length=50, field_name="Role Name")
    if parent_role_id:
        parent_role_id = validate.validate_uuid(parent_role_id, "Parent Role ID")

    # Check if role name already exists
    existing_role = await session.execute(select(Role).where(Role.name == name))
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
        created_by=current_user.id,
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
        "parent_role_id": (
            str(new_role.parent_role_id) if new_role.parent_role_id else None
        ),
        "is_system_role": new_role.is_system_role,
        "is_active": new_role.is_active,
        "created_at": new_role.created_at,
    }


# Permissions Endpoints
@router.get("/permissions")
@handle_service_errors
async def list_permissions(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    module: ModuleEnum | None = None,
    action: PermissionLevelEnum | None = None,
    scope: PermissionScopeEnum | None = None,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
):
    """List all permissions with filtering"""
    
    # Add validation
    validate.validate_positive_number(skip, "Skip")
    validate.validate_positive_number(limit, "Limit")
    validate.validate_number_range(limit, min_value=1, max_value=1000, field_name="Limit")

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
    query = (
        query.offset(skip).limit(limit).order_by(Permission.module, Permission.action)
    )

    result = await session.execute(query)
    permissions = result.scalars().all()
    
    # Get total count for pagination
    count_query = select(func.count(Permission.id)).where(and_(*filters))
    total_count = await session.scalar(count_query)

    permission_data = [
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
            "created_at": perm.created_at,
        }
        for perm in permissions
    ]
    
    return APIResponse.paginated(
        data=permission_data,
        total=total_count,
        page=skip // limit + 1,
        size=limit
    )


@router.get("/permissions/{permission_id}")
@handle_service_errors
async def get_permission(
    permission_id: UUID,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get permission details by ID"""
    
    # Add validation
    permission_id = validate.validate_uuid(permission_id, "Permission ID")

    result = await session.execute(
        select(Permission).where(Permission.id == permission_id)
    )
    permission = result.scalar_one_or_none()

    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")

    permission_data = {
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
        "created_at": permission.created_at,
    }
    
    return APIResponse.success(data=permission_data, message="Permission retrieved successfully")


# Role-Permission Assignment Endpoints
@router.post("/roles/{role_id}/permissions/{permission_id}")
@handle_db_transaction(commit_transaction=True, success_message="Permission assigned to role successfully")
async def assign_permission_to_role(
    role_id: UUID,
    permission_id: UUID,
    is_granted: bool = True,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Assign a permission to a role"""
    
    # Add validation
    role_id = validate.validate_uuid(role_id, "Role ID")
    permission_id = validate.validate_uuid(permission_id, "Permission ID")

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
            RolePermission.permission_id == permission_id,
        )
    )

    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=400, detail="Permission already assigned to role"
        )

    # Create assignment
    role_permission = RolePermission(
        role_id=role_id,
        permission_id=permission_id,
        is_granted=is_granted,
        created_by=current_user.id,
    )

    session.add(role_permission)
    await session.commit()

    return {"message": "Permission assigned to role successfully"}


@router.delete("/roles/{role_id}/permissions/{permission_id}")
@handle_db_transaction(commit_transaction=True, success_message="Permission removed from role successfully")
async def remove_permission_from_role(
    role_id: UUID,
    permission_id: UUID,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Remove a permission from a role"""
    
    # Add validation
    role_id = validate.validate_uuid(role_id, "Role ID")
    permission_id = validate.validate_uuid(permission_id, "Permission ID")

    # Find the role-permission assignment
    result = await session.execute(
        select(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id,
        )
    )
    role_permission = result.scalar_one_or_none()

    if not role_permission:
        raise HTTPException(status_code=404, detail="Permission assignment not found")

    await session.delete(role_permission)
    await session.commit()

    return {"message": "Permission removed from role successfully"}


# Employee Role Assignment Endpoints
@router.get("/employees/{employee_id}/roles")
@handle_service_errors
async def get_employee_roles(
    employee_id: UUID,
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get all roles assigned to an employee"""
    
    # Add validation
    employee_id = validate.validate_uuid(employee_id, "Employee ID")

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
                "role_type": role.role_type,
            },
            "assigned_at": emp_role.assigned_at,
            "assigned_by": str(emp_role.assigned_by) if emp_role.assigned_by else None,
            "context": emp_role.context,
            "is_primary": emp_role.is_primary,
        }
        for emp_role, role in result.all()
    ]

    return APIResponse.success(data=employee_roles, message="Employee roles retrieved successfully")


@router.post("/employees/{employee_id}/roles/{role_id}")
@handle_db_transaction(commit_transaction=True, success_message="Role assigned to employee successfully")
async def assign_role_to_employee(
    employee_id: UUID,
    role_id: UUID,
    is_primary: bool = False,
    context: str | None = None,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Assign a role to an employee"""
    
    # Add validation
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    role_id = validate.validate_uuid(role_id, "Role ID")
    if context:
        validate.validate_string_length(context, max_length=500, field_name="Context")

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
            EmployeeRole.is_active == True,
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
        assigned_by=current_user.id,
    )

    session.add(employee_role)

    # Sync boolean flags based on role assignment using comprehensive utility
    from src.utils.role_sync import sync_employee_flags

    sync_result = await sync_employee_flags(session, employee)

    await session.commit()

    return {
        "message": "Role assigned to employee successfully",
        "sync_result": sync_result,
    }


@router.delete("/employees/{employee_id}/roles/{role_id}")
@handle_db_transaction(commit_transaction=True, success_message="Role removed from employee successfully")
async def remove_role_from_employee(
    employee_id: UUID,
    role_id: UUID,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Remove a role from an employee"""
    
    # Add validation
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    role_id = validate.validate_uuid(role_id, "Role ID")

    # Check if employee exists
    employee = await session.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Find and deactivate the role assignment
    result = await session.execute(
        select(EmployeeRole).where(
            EmployeeRole.employee_id == employee_id,
            EmployeeRole.role_id == role_id,
            EmployeeRole.is_active == True,
        )
    )

    employee_role = result.scalar_one_or_none()
    if not employee_role:
        raise HTTPException(status_code=404, detail="Role assignment not found")

    # Deactivate the role assignment
    employee_role.is_active = False
    employee_role.revoked_at = datetime.utcnow()
    employee_role.revoked_by = current_user.id

    # Re-sync all boolean flags based on remaining active roles using comprehensive utility
    from src.utils.role_sync import sync_employee_flags

    sync_result = await sync_employee_flags(session, employee)

    await session.commit()

    return {
        "message": "Role removed from employee successfully",
        "sync_result": sync_result,
    }


@router.post("/utility/sync-role-flags")
@handle_db_transaction(commit_transaction=True, success_message="Role flags synced successfully")
async def sync_all_role_flags(
    use_bulk_sql: bool = False,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Utility endpoint to sync boolean flags for all employees based on their role assignments"""

    from src.utils.role_sync import bulk_sync_all_roles, sync_all_employees

    if use_bulk_sql:
        # Use fast SQL-based bulk sync
        sync_stats = await bulk_sync_all_roles(session)
        await session.commit()

        return {
            "message": "Successfully performed bulk SQL sync for all employees",
            "method": "bulk_sql",
            "statistics": sync_stats,
        }
    else:
        # Use individual employee sync (more detailed)
        sync_results = await sync_all_employees(session)
        await session.commit()

        return {
            "message": f"Successfully synced role flags for {len(sync_results)} employees",
            "method": "individual",
            "synced_employees": len(sync_results),
            "sync_details": sync_results[:10],  # Show first 10 for brevity
        }


@router.post("/utility/sync-employee/{employee_id}")
@handle_db_transaction(commit_transaction=True, success_message="Employee role flags synced successfully")
async def sync_single_employee_flags(
    employee_id: UUID,
    current_user: Employee = Depends(get_current_admin_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Utility endpoint to sync boolean flags for a specific employee"""
    
    # Add validation
    employee_id = validate.validate_uuid(employee_id, "Employee ID")

    from src.utils.role_sync import sync_employee_by_id

    sync_result = await sync_employee_by_id(session, employee_id)

    if not sync_result:
        raise HTTPException(status_code=404, detail="Employee not found")

    await session.commit()

    return {
        "message": "Successfully synced employee role flags",
        "sync_result": sync_result,
    }


# Statistics and Summary Endpoints
@router.get("/stats/overview")
@handle_service_errors
async def get_rbac_stats(
    current_user: Employee = Depends(get_current_hr_user),
    session: AsyncSession = Depends(get_async_session),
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
        select(func.count(func.distinct(EmployeeRole.employee_id))).where(
            EmployeeRole.is_active == True
        )
    )

    stats_data = {
        "total_roles": roles_count,
        "total_permissions": permissions_count,
        "total_role_assignments": role_assignments_count,
        "employees_with_roles": employees_with_roles,
        "system_roles": await session.scalar(
            select(func.count(Role.id)).where(
                Role.is_system_role == True, Role.is_active == True
            )
        ),
        "custom_roles": await session.scalar(
            select(func.count(Role.id)).where(
                Role.is_system_role == False, Role.is_active == True
            )
        ),
    }
    
    return APIResponse.success(data=stats_data, message="RBAC statistics retrieved successfully")
