#!/usr/bin/env python3
"""
Add comprehensive HR roles and permissions to the RBAC system
This script adds HR Manager and HR Coordinator roles with full HR module access
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from datetime import datetime

from src.core.config import get_settings
from src.models.rbac import Role, Permission, RolePermission
from src.core.enums import (
    ModuleEnum, PermissionLevelEnum, PermissionScopeEnum, 
    RoleTypeEnum
)

settings = get_settings()

async def add_hr_permissions_and_roles():
    """Add comprehensive HR permissions and roles"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        print("🏢 Adding Comprehensive HR Roles & Permissions")
        print("=" * 50)
        
        # Define comprehensive HR permissions
        hr_permissions = [
            # HR Module - Full Access
            {
                "name": "hr_read_all",
                "display_name": "HR Read All Data",
                "description": "Full read access to all HR data and reports",
                "module": ModuleEnum.HR,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "hr_write_all",
                "display_name": "HR Manage All Data",
                "description": "Full HR management capabilities across all modules",
                "module": ModuleEnum.HR,
                "action": PermissionLevelEnum.READ_WRITE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Compensation/Comp-Off Module
            {
                "name": "comp_off_read_all",
                "display_name": "View All Comp-Off Records",
                "description": "View all compensation and comp-off records",
                "module": ModuleEnum.COMP_OFF,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "comp_off_write_all",
                "display_name": "Manage All Comp-Off Records",
                "description": "Create, update, and manage all comp-off records",
                "module": ModuleEnum.COMP_OFF,
                "action": PermissionLevelEnum.READ_WRITE,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "comp_off_approve",
                "display_name": "Approve Comp-Off Requests",
                "description": "Approve or reject compensation off requests",
                "module": ModuleEnum.COMP_OFF,
                "action": PermissionLevelEnum.APPROVE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Department Management
            {
                "name": "department_read_all",
                "display_name": "View All Departments",
                "description": "View all department information and structure",
                "module": ModuleEnum.DEPARTMENT,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "department_write_all",
                "display_name": "Manage All Departments",
                "description": "Create, update, and manage department structure",
                "module": ModuleEnum.DEPARTMENT,
                "action": PermissionLevelEnum.READ_WRITE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Project Management
            {
                "name": "project_read_all",
                "display_name": "View All Projects",
                "description": "View all project information and assignments",
                "module": ModuleEnum.PROJECT,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "project_write_all",
                "display_name": "Manage All Projects",
                "description": "Create, update, and manage project assignments",
                "module": ModuleEnum.PROJECT,
                "action": PermissionLevelEnum.READ_WRITE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Punch/Attendance Management
            {
                "name": "punch_read_all",
                "display_name": "View All Attendance Records",
                "description": "View all employee punch/attendance records",
                "module": ModuleEnum.PUNCH,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "punch_write_all",
                "display_name": "Manage All Attendance Records",
                "description": "Manage and correct attendance records",
                "module": ModuleEnum.PUNCH,
                "action": PermissionLevelEnum.READ_WRITE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Shift Management
            {
                "name": "shift_read_all",
                "display_name": "View All Shift Schedules",
                "description": "View all employee shift schedules and patterns",
                "module": ModuleEnum.SHIFT,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "shift_write_all",
                "display_name": "Manage All Shift Schedules",
                "description": "Create and manage employee shift schedules",
                "module": ModuleEnum.SHIFT,
                "action": PermissionLevelEnum.READ_WRITE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Regularization Management
            {
                "name": "regularization_read_all",
                "display_name": "View All Regularization Requests",
                "description": "View all attendance regularization requests",
                "module": ModuleEnum.REGULARIZATION,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
            {
                "name": "regularization_approve",
                "display_name": "Approve Regularization Requests",
                "description": "Approve or reject attendance regularization requests",
                "module": ModuleEnum.REGULARIZATION,
                "action": PermissionLevelEnum.APPROVE,
                "scope": PermissionScopeEnum.ALL,
            },
            
            # Finance Access for HR
            {
                "name": "finance_read_hr",
                "display_name": "HR Finance Read Access",
                "description": "Read access to employee financial data for HR purposes",
                "module": ModuleEnum.FINANCE,
                "action": PermissionLevelEnum.READ,
                "scope": PermissionScopeEnum.ALL,
            },
        ]
        
        print(f"\n📝 Creating {len(hr_permissions)} HR permissions...")
        
        # Create permissions
        created_permissions = {}
        for perm_data in hr_permissions:
            # Check if permission already exists
            existing_perm = await session.execute(
                select(Permission).where(Permission.name == perm_data["name"])
            )
            if existing_perm.scalar_one_or_none():
                print(f"  ⏭️  Permission '{perm_data['name']}' already exists")
                continue
            
            permission = Permission(
                **perm_data,
                is_system_permission=True,
                is_active=True
            )
            session.add(permission)
            await session.flush()  # Get the ID
            created_permissions[perm_data["name"]] = permission
            print(f"  ✅ Created: {perm_data['display_name']}")
        
        await session.commit()
        print(f"✅ HR permissions created successfully!")
        
        # Define HR roles
        hr_roles = [
            {
                "name": "hr_manager",
                "display_name": "HR Manager",
                "description": "Senior HR manager with full access to all HR modules and employee management",
                "role_type": RoleTypeEnum.HR_MANAGER,
                "is_system_role": True,
                "permissions": [
                    # Employee management
                    "employee_read_all", "employee_write_all",
                    # HR module
                    "hr_read_all", "hr_write_all",
                    # Leaves
                    "leaves_read_all", "leaves_approve",
                    # Comp-off
                    "comp_off_read_all", "comp_off_write_all", "comp_off_approve",
                    # Department
                    "department_read_all", "department_write_all",
                    # Project
                    "project_read_all", "project_write_all",
                    # Attendance/Punch
                    "punch_read_all", "punch_write_all",
                    # Shifts
                    "shift_read_all", "shift_write_all",
                    # Regularization
                    "regularization_read_all", "regularization_approve",
                    # Finance (read access)
                    "finance_read_hr",
                    # Reports
                    "reports_read_all", "reports_manage"
                ]
            },
            {
                "name": "hr_coordinator",
                "display_name": "HR Coordinator", 
                "description": "HR coordinator with comprehensive read access and limited write permissions",
                "role_type": RoleTypeEnum.HR,
                "is_system_role": True,
                "permissions": [
                    # Employee management (read all, limited write)
                    "employee_read_all", "employee_read_department",
                    # HR module
                    "hr_read_all",
                    # Leaves
                    "leaves_read_all",
                    # Comp-off
                    "comp_off_read_all", "comp_off_write_all",
                    # Department
                    "department_read_all",
                    # Project
                    "project_read_all",
                    # Attendance/Punch
                    "punch_read_all",
                    # Shifts
                    "shift_read_all",
                    # Regularization
                    "regularization_read_all",
                    # Finance (read access)
                    "finance_read_hr",
                    # Reports
                    "reports_read_all"
                ]
            },
            {
                "name": "hr_executive",
                "display_name": "HR Executive",
                "description": "Junior HR role with essential HR access and limited permissions",
                "role_type": RoleTypeEnum.HR,
                "is_system_role": True,
                "permissions": [
                    # Employee management (limited)
                    "employee_read_all", "employee_read_department",
                    # HR module (read only)
                    "hr_read_all",
                    # Leaves (read only)
                    "leaves_read_all",
                    # Comp-off (read only)
                    "comp_off_read_all",
                    # Department (read only)
                    "department_read_all",
                    # Project (read only)
                    "project_read_all",
                    # Attendance/Punch (read only)
                    "punch_read_all",
                    # Shifts (read only)
                    "shift_read_all",
                    # Reports (read only)
                    "reports_read_all"
                ]
            }
        ]
        
        print(f"\n🎭 Creating {len(hr_roles)} HR roles...")
        
        # Create roles
        for role_data in hr_roles:
            permission_names = role_data.pop("permissions", [])
            
            # Check if role already exists
            existing_role = await session.execute(
                select(Role).where(Role.name == role_data["name"])
            )
            if existing_role.scalar_one_or_none():
                print(f"  ⏭️  Role '{role_data['name']}' already exists")
                continue
            
            # Create role
            role = Role(**role_data)
            session.add(role)
            await session.flush()  # Get the ID
            
            # Assign permissions to role
            assigned_count = 0
            for perm_name in permission_names:
                # Find permission by name
                perm_result = await session.execute(
                    select(Permission).where(Permission.name == perm_name)
                )
                permission = perm_result.scalar_one_or_none()
                
                if permission:
                    role_permission = RolePermission(
                        role_id=role.id,
                        permission_id=permission.id,
                        is_granted=True
                    )
                    session.add(role_permission)
                    assigned_count += 1
                else:
                    print(f"    ⚠️  Permission '{perm_name}' not found for role '{role_data['name']}'")
            
            print(f"  ✅ Created: {role_data['display_name']} with {assigned_count} permissions")
        
        await session.commit()
        
        # Get final counts
        from sqlalchemy import func
        roles_count = await session.scalar(select(func.count(Role.id)))
        permissions_count = await session.scalar(select(func.count(Permission.id)))
        
        print(f"\n🎉 HR Roles & Permissions Setup Complete!")
        print(f"📊 Total System Summary:")
        print(f"   - {permissions_count} permissions")
        print(f"   - {roles_count} roles")
        print(f"\n✅ HR team now has comprehensive access to all HRMS modules!")
        print(f"🔗 View at: http://localhost:8000/admin/roles")

if __name__ == "__main__":
    asyncio.run(add_hr_permissions_and_roles())