#!/usr/bin/env python3
"""
Seed script for RBAC (Roles and Permissions) system
Creates default roles and permissions for the HRMS system
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from datetime import datetime

from src.core.config import get_settings
from src.models.rbac import Role, Permission, RolePermission
from src.core.enums import (
    ModuleEnum, PermissionLevelEnum, PermissionScopeEnum, 
    RoleTypeEnum, ContextTypeEnum
)

settings = get_settings()

# Create async engine
async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
engine = create_async_engine(async_db_url)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def create_default_permissions():
    """Create default system permissions"""
    permissions_data = [
        # Employee Management Permissions
        {
            "name": "employee_read_all",
            "display_name": "Read All Employees",
            "description": "View all employee records across the organization",
            "module": ModuleEnum.EMPLOYEE,
            "action": PermissionLevelEnum.READ,
            "scope": PermissionScopeEnum.ALL,
            "is_system_permission": True
        },
        {
            "name": "employee_read_department",
            "display_name": "Read Department Employees", 
            "description": "View employee records within own department",
            "module": ModuleEnum.EMPLOYEE,
            "action": PermissionLevelEnum.READ,
            "scope": PermissionScopeEnum.DEPARTMENT,
            "is_system_permission": True
        },
        {
            "name": "employee_read_own",
            "display_name": "Read Own Profile",
            "description": "View own employee profile",
            "module": ModuleEnum.EMPLOYEE,
            "action": PermissionLevelEnum.READ,
            "scope": PermissionScopeEnum.SELF,
            "is_system_permission": True
        },
        {
            "name": "employee_write_all",
            "display_name": "Manage All Employees",
            "description": "Create, update, delete all employee records",
            "module": ModuleEnum.EMPLOYEE,
            "action": PermissionLevelEnum.READ_WRITE,
            "scope": PermissionScopeEnum.ALL,
            "is_system_permission": True
        },
        {
            "name": "employee_write_own",
            "display_name": "Update Own Profile",
            "description": "Update own employee profile",
            "module": ModuleEnum.EMPLOYEE,
            "action": PermissionLevelEnum.READ_WRITE,
            "scope": PermissionScopeEnum.SELF,
            "is_system_permission": True
        },
        
        # Leave Management Permissions
        {
            "name": "leaves_read_all",
            "display_name": "View All Leaves",
            "description": "View all leave requests across organization",
            "module": ModuleEnum.LEAVES,
            "action": PermissionLevelEnum.READ,
            "scope": PermissionScopeEnum.ALL,
            "is_system_permission": True
        },
        {
            "name": "leaves_approve",
            "display_name": "Approve Leave Requests",
            "description": "Approve or reject leave requests",
            "module": ModuleEnum.LEAVES,
            "action": PermissionLevelEnum.APPROVE,
            "scope": PermissionScopeEnum.DEPARTMENT,
            "is_system_permission": True
        },
        {
            "name": "leaves_manage_own",
            "display_name": "Manage Own Leaves",
            "description": "Create and manage own leave requests",
            "module": ModuleEnum.LEAVES,
            "action": PermissionLevelEnum.READ_WRITE,
            "scope": PermissionScopeEnum.SELF,
            "is_system_permission": True
        },
        
        # Reports Management
        {
            "name": "reports_read_all",
            "display_name": "View All Reports",
            "description": "View all system reports and analytics",
            "module": ModuleEnum.REPORTS,
            "action": PermissionLevelEnum.READ,
            "scope": PermissionScopeEnum.ALL,
            "is_system_permission": True
        },
        {
            "name": "reports_manage",
            "display_name": "Manage Reports",
            "description": "Create and manage system reports",
            "module": ModuleEnum.REPORTS,
            "action": PermissionLevelEnum.READ_WRITE,
            "scope": PermissionScopeEnum.ALL,
            "is_system_permission": True
        },
        
        # System Administration
        {
            "name": "settings_admin",
            "display_name": "System Administration",
            "description": "Full system administration access",
            "module": ModuleEnum.SETTINGS,
            "action": PermissionLevelEnum.ADMIN,
            "scope": PermissionScopeEnum.ALL,
            "is_system_permission": True
        }
    ]
    
    return permissions_data


async def create_default_roles():
    """Create default system roles"""
    roles_data = [
        {
            "name": "super_admin",
            "display_name": "Super Administrator",
            "description": "Full system access with all permissions",
            "role_type": RoleTypeEnum.SUPER_ADMIN,
            "is_system_role": True,
            "permissions": [
                "employee_write_all", "leaves_read_all", "leaves_approve", 
                "reports_read_all", "reports_manage", "settings_admin"
            ]
        },
        {
            "name": "department_manager",
            "display_name": "Department Manager",
            "description": "Manage department employees and operations",
            "role_type": RoleTypeEnum.MANAGER,
            "is_system_role": True,
            "permissions": [
                "employee_read_department", "leaves_approve"
            ]
        },
        {
            "name": "team_lead",
            "display_name": "Team Lead",
            "description": "Lead team members and basic management",
            "role_type": RoleTypeEnum.TEAM_LEAD,
            "is_system_role": True,
            "permissions": [
                "employee_read_department"
            ]
        },
        {
            "name": "employee",
            "display_name": "Employee",
            "description": "Standard employee with basic access",
            "role_type": RoleTypeEnum.EMPLOYEE,
            "is_system_role": True,
            "permissions": [
                "employee_read_own", "employee_write_own", "leaves_manage_own"
            ]
        }
    ]
    
    return roles_data


async def seed_rbac_data():
    """Seed the database with RBAC data"""
    async with AsyncSessionLocal() as session:
        try:
            print("🔑 Starting RBAC seed process...")
            
            # Create permissions first
            print("📝 Creating permissions...")
            permissions_data = await create_default_permissions()
            permission_map = {}
            
            for perm_data in permissions_data:
                # Check if permission already exists
                existing_perm = await session.execute(
                    select(Permission).where(Permission.name == perm_data["name"])
                )
                if existing_perm.scalar_one_or_none():
                    print(f"  ⏭️  Permission '{perm_data['name']}' already exists")
                    continue
                
                print(f"  🔄 Creating permission: {perm_data['name']} with module={perm_data['module']}, action={perm_data['action']}, scope={perm_data['scope']}")
                permission = Permission(**perm_data)
                session.add(permission)
                await session.flush()  # Flush to get the ID
                permission_map[perm_data["name"]] = permission
                print(f"  ✅ Created permission: {perm_data['display_name']}")
            
            await session.commit()
            
            # Create roles
            print("🎭 Creating roles...")
            roles_data = await create_default_roles()
            
            for role_data in roles_data:
                # Extract permissions list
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
                await session.flush()  # Flush to get the ID
                
                # Assign permissions to role
                for perm_name in permission_names:
                    # Find permission by name
                    if perm_name in permission_map:
                        permission = permission_map[perm_name]
                    else:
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
                
                print(f"  ✅ Created role: {role_data['display_name']} with {len(permission_names)} permissions")
            
            await session.commit()
            
            # Get final counts
            roles_count = await session.scalar(select(func.count(Role.id)))
            permissions_count = await session.scalar(select(func.count(Permission.id)))
            
            print(f"\n🎉 RBAC seed completed successfully!")
            print(f"📊 Created/Verified:")
            print(f"   - {permissions_count} permissions")
            print(f"   - {roles_count} roles")
            print(f"\n✅ You can now view roles at: http://localhost:8000/admin/roles")
            
        except Exception as e:
            print(f"❌ Error seeding RBAC data: {e}")
            await session.rollback()
            raise


if __name__ == "__main__":
    from sqlalchemy import func
    asyncio.run(seed_rbac_data())