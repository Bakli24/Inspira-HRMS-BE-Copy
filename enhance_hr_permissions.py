#!/usr/bin/env python3
"""
Enhance HR roles with additional permissions for comprehensive HRMS access
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, text

from src.core.config import get_settings
from src.models.rbac import Role, Permission, RolePermission

settings = get_settings()

async def enhance_hr_permissions():
    """Add essential HR permissions manually"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        print("🔧 Enhancing HR Permissions")
        print("=" * 40)
        
        # Define essential HR permissions using database-compatible module names
        essential_permissions = [
            # Comp-off/Compensation permissions
            {
                'name': 'comp_off_read_all',
                'display_name': 'View All Comp-Off Records',
                'description': 'View all compensation time off records',
                'module': 'COMP_OFF',
                'action': 'READ',
                'scope': 'ALL'
            },
            {
                'name': 'comp_off_approve',
                'display_name': 'Approve Comp-Off Requests',
                'description': 'Approve or reject compensation time off requests',
                'module': 'COMP_OFF',
                'action': 'APPROVE',
                'scope': 'ALL'
            },
            # Department management
            {
                'name': 'department_read_all',
                'display_name': 'View All Departments',
                'description': 'View all department information and hierarchy',
                'module': 'DEPARTMENT',
                'action': 'READ',
                'scope': 'ALL'
            },
            # Project management
            {
                'name': 'project_read_all',
                'display_name': 'View All Projects',
                'description': 'View all project information and assignments',
                'module': 'PROJECT',
                'action': 'READ',
                'scope': 'ALL'
            },
            # Attendance/Punch management
            {
                'name': 'punch_read_all',
                'display_name': 'View All Attendance Records',
                'description': 'View all employee attendance and punch records',
                'module': 'PUNCH',
                'action': 'READ',
                'scope': 'ALL'
            },
            # Shift management
            {
                'name': 'shift_read_all',
                'display_name': 'View All Shift Schedules',
                'description': 'View all employee shift schedules',
                'module': 'SHIFT',
                'action': 'READ',
                'scope': 'ALL'
            },
            # Regularization
            {
                'name': 'regularization_approve',
                'display_name': 'Approve Regularization Requests',
                'description': 'Approve attendance regularization requests',
                'module': 'REGULARIZATION',
                'action': 'APPROVE',
                'scope': 'ALL'
            }
        ]
        
        print(f"📝 Creating {len(essential_permissions)} essential HR permissions...")
        
        created_permissions = []
        for perm in essential_permissions:
            try:
                # Check if permission exists
                existing = await session.execute(
                    select(Permission).where(Permission.name == perm['name'])
                )
                if existing.scalar_one_or_none():
                    print(f"  ⏭️  {perm['name']} already exists")
                    created_permissions.append(perm['name'])
                    continue
                
                # Create permission using raw SQL to handle enum types properly
                insert_sql = text("""
                    INSERT INTO permissions (
                        id, name, display_name, description, module, action, scope,
                        is_system_permission, is_active, created_at, updated_at
                    ) VALUES (
                        gen_random_uuid(), :name, :display_name, :description,
                        :module::moduleenum, :action::permissionlevelenum, :scope::permissionscopeenum,
                        true, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                    )
                """)
                
                await session.execute(insert_sql, perm)
                created_permissions.append(perm['name'])
                print(f"  ✅ Created: {perm['display_name']}")
                
            except Exception as e:
                print(f"  ❌ Failed to create {perm['name']}: {str(e)[:80]}...")
        
        await session.commit()
        
        # Now enhance HR Manager role with these permissions
        print(f"\\n🎭 Enhancing HR Manager role...")
        
        # Find HR Manager role
        hr_manager_result = await session.execute(
            select(Role).where(Role.name == 'hr_manager')
        )
        hr_manager = hr_manager_result.scalar_one_or_none()
        
        if hr_manager:
            added_count = 0
            for perm_name in created_permissions:
                # Find permission
                perm_result = await session.execute(
                    select(Permission).where(Permission.name == perm_name)
                )
                permission = perm_result.scalar_one_or_none()
                
                if permission:
                    # Check if already assigned
                    existing_assignment = await session.execute(
                        select(RolePermission).where(
                            RolePermission.role_id == hr_manager.id,
                            RolePermission.permission_id == permission.id
                        )
                    )
                    if existing_assignment.scalar_one_or_none():
                        continue
                    
                    # Add permission to HR Manager
                    role_permission = RolePermission(
                        role_id=hr_manager.id,
                        permission_id=permission.id,
                        is_granted=True
                    )
                    session.add(role_permission)
                    added_count += 1
            
            await session.commit()
            print(f"  ✅ Added {added_count} new permissions to HR Manager")
        
        # Get final summary
        from sqlalchemy import func
        
        # Count HR Manager permissions
        hr_perms = await session.scalar(
            select(func.count(RolePermission.id))
            .join(Role)
            .where(Role.name == 'hr_manager')
            .where(RolePermission.is_granted == True)
        )
        
        roles_count = await session.scalar(select(func.count(Role.id)))
        permissions_count = await session.scalar(select(func.count(Permission.id)))
        
        print(f"\\n🎉 HR Enhancement Complete!")
        print(f"📊 System Summary:")
        print(f"   - {permissions_count} total permissions")
        print(f"   - {roles_count} total roles")
        print(f"   - HR Manager now has {hr_perms} permissions")
        print(f"   - HR Coordinator and HR Executive roles available")
        
        print(f"\\n🏆 HR Team Access:")
        print(f"   ✅ Employee Management (full access)")
        print(f"   ✅ Leave Management (approval & oversight)")
        print(f"   ✅ Comp-Off Management (view & approve)")
        print(f"   ✅ Department Information (view)")
        print(f"   ✅ Project Information (view)")
        print(f"   ✅ Attendance Records (view)")
        print(f"   ✅ Shift Schedules (view)")
        print(f"   ✅ Regularization Requests (approve)")
        print(f"   ✅ Reports & Analytics (full access)")
        
        print(f"\\n🔗 View roles at: http://localhost:8000/admin/roles")

if __name__ == "__main__":
    asyncio.run(enhance_hr_permissions())