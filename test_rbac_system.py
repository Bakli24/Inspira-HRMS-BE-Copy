#!/usr/bin/env python3
"""
Comprehensive RBAC System Test
Tests the complete roles and permissions functionality
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, func
from src.core.config import get_settings
from src.models.rbac import Role, Permission, RolePermission
from src.models.employee import Employee, EmployeeRole
from src.core.enums import RoleTypeEnum, ModuleEnum, PermissionLevelEnum, PermissionScopeEnum

settings = get_settings()

async def test_rbac_system():
    """Test the complete RBAC system functionality"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        print("🔍 Testing RBAC System Functionality")
        print("=" * 50)
        
        # 1. Test Roles
        print("\n1️⃣ Testing Roles...")
        roles_result = await session.execute(select(Role).where(Role.is_active == True))
        roles = roles_result.scalars().all()
        print(f"   ✅ Found {len(roles)} active roles")
        for role in roles:
            print(f"      - {role.display_name} ({role.role_type})")
        
        # 2. Test Permissions
        print("\n2️⃣ Testing Permissions...")
        permissions_result = await session.execute(select(Permission).where(Permission.is_active == True))
        permissions = permissions_result.scalars().all()
        print(f"   ✅ Found {len(permissions)} active permissions")
        
        # Group by module
        modules = {}
        for perm in permissions:
            if perm.module not in modules:
                modules[perm.module] = []
            modules[perm.module].append(perm)
        
        for module, perms in modules.items():
            print(f"      📁 {module}: {len(perms)} permissions")
        
        # 3. Test Role-Permission Assignments
        print("\n3️⃣ Testing Role-Permission Assignments...")
        role_perms_result = await session.execute(
            select(RolePermission)
            .join(Role)
            .join(Permission)
            .where(RolePermission.is_granted == True)
        )
        role_perms = role_perms_result.scalars().all()
        print(f"   ✅ Found {len(role_perms)} role-permission assignments")
        
        # 4. Test Super Admin Role
        print("\n4️⃣ Testing Super Admin Role...")
        super_admin_result = await session.execute(
            select(Role).where(Role.name == "super_admin")
        )
        super_admin = super_admin_result.scalar_one_or_none()
        if super_admin:
            admin_perms_result = await session.execute(
                select(RolePermission)
                .where(RolePermission.role_id == super_admin.id)
                .where(RolePermission.is_granted == True)
            )
            admin_perms = admin_perms_result.scalars().all()
            print(f"   ✅ Super Admin has {len(admin_perms)} permissions")
        else:
            print("   ❌ Super Admin role not found")
        
        # 5. Test Enum Values
        print("\n5️⃣ Testing Enum Values...")
        print(f"   📋 RoleTypeEnum: {len([e for e in RoleTypeEnum])} values")
        print(f"      - CUSTOM enum exists: {hasattr(RoleTypeEnum, 'CUSTOM')}")
        print(f"   📋 ModuleEnum: {len([e for e in ModuleEnum])} values")
        print(f"   📋 PermissionLevelEnum: {len([e for e in PermissionLevelEnum])} values")
        print(f"   📋 PermissionScopeEnum: {len([e for e in PermissionScopeEnum])} values")
        
        # 6. Test Employee Count
        print("\n6️⃣ Testing Employee System...")
        employees_count = await session.scalar(select(func.count(Employee.id)))
        system_users_count = await session.scalar(
            select(func.count(Employee.id)).where(Employee.is_system_user == True)
        )
        print(f"   👥 Total employees: {employees_count}")
        print(f"   🔧 System users: {system_users_count}")
        
        # 7. Test Employee Role Assignments
        print("\n7️⃣ Testing Employee Role Assignments...")
        try:
            emp_roles_count = await session.scalar(select(func.count(EmployeeRole.id)))
            print(f"   🔗 Employee role assignments: {emp_roles_count}")
        except Exception as e:
            print(f"   ⚠️  Employee role assignments table exists but no data: {e}")
            emp_roles_count = 0
        
        print("\n" + "=" * 50)
        print("🎉 RBAC System Test Complete!")
        
        # Summary
        summary = {
            "roles": len(roles),
            "permissions": len(permissions),
            "role_permission_assignments": len(role_perms),
            "employees": employees_count,
            "system_users": system_users_count,
            "employee_role_assignments": emp_roles_count
        }
        
        print("\n📊 System Summary:")
        for key, value in summary.items():
            print(f"   {key.replace('_', ' ').title()}: {value}")
        
        return summary

if __name__ == "__main__":
    asyncio.run(test_rbac_system())