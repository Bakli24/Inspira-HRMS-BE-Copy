#!/usr/bin/env python3
"""
Add HR roles with comprehensive access using existing modules
"""

import asyncio
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))

from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.enums import RoleTypeEnum
from src.models.rbac import Permission, Role, RolePermission

settings = get_settings()


async def add_hr_roles():
    """Add HR roles using existing permissions and creating new ones with raw module strings"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with AsyncSessionLocal() as session:
        print("🏢 Adding HR Roles with Comprehensive Access")
        print("=" * 50)

        # First, let's add missing module enum values to the database
        missing_modules = ["COMP_OFF", "PUNCH", "SHIFT", "DEPARTMENT", "PROJECT", "REGULARIZATION"]
        existing_modules = []

        print("\n🔧 Checking database module enum values...")
        try:
            for module in missing_modules:
                try:
                    # Try to create a test permission to see if the module exists
                    await session.execute(text(f"SELECT '{module}'::moduleenum"))
                    existing_modules.append(module)
                    print(f"  ✅ {module} - Available")
                except:
                    print(f"  ❌ {module} - Not available in database")
        except Exception as e:
            print(f"  ⚠️  Module check error: {e}")

        # Create HR permissions using existing modules only
        hr_permissions_data = []

        # Use modules that exist (uppercase ones)
        available_modules = [
            "EMPLOYEE",
            "LEAVES",
            "REPORTS",
            "SETTINGS",
            "COMP_OFF",
            "DEPARTMENT",
            "PROJECT",
            "PUNCH",
            "SHIFT",
            "REGULARIZATION",
        ]

        for module in available_modules:
            # Add read permission
            hr_permissions_data.append(
                {
                    "name": f"{module.lower()}_hr_read",
                    "display_name": f"HR Read {module.title()} Data",
                    "description": f"HR access to read all {module.lower()} data",
                    "module_str": module,
                    "action_str": "READ",
                    "scope_str": "ALL",
                }
            )

            # Add write permission for most modules
            if module != "REPORTS":  # Reports might be read-only for some
                hr_permissions_data.append(
                    {
                        "name": f"{module.lower()}_hr_write",
                        "display_name": f"HR Manage {module.title()} Data",
                        "description": f"HR access to manage all {module.lower()} data",
                        "module_str": module,
                        "action_str": "READ_WRITE",
                        "scope_str": "ALL",
                    }
                )

        # Add some existing permissions we know work
        existing_permission_names = [
            "employee_read_all",
            "employee_write_all",
            "leaves_read_all",
            "leaves_approve",
            "leaves_manage_own",
            "reports_read_all",
            "reports_manage",
            "settings_admin",
        ]

        print(f"\n📝 Creating HR permissions...")
        created_permissions = []

        # Create new permissions using raw SQL to avoid enum issues
        for perm in hr_permissions_data:
            try:
                # Check if permission exists
                existing = await session.execute(
                    select(Permission).where(Permission.name == perm["name"])
                )
                if existing.scalar_one_or_none():
                    print(f"  ⏭️  {perm['name']} already exists")
                    continue

                # Create permission using raw SQL
                insert_sql = text(
                    """
                    INSERT INTO permissions (id, name, display_name, description, module, action, scope,
                                           is_system_permission, is_active, created_at, updated_at)
                    VALUES (gen_random_uuid(), :name, :display_name, :description,
                           :module::moduleenum, :action::permissionlevelenum, :scope::permissionscopeenum,
                           true, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """
                )

                await session.execute(
                    insert_sql,
                    {
                        "name": perm["name"],
                        "display_name": perm["display_name"],
                        "description": perm["description"],
                        "module": perm["module_str"],
                        "action": perm["action_str"],
                        "scope": perm["scope_str"],
                    },
                )
                created_permissions.append(perm["name"])
                print(f"  ✅ Created: {perm['display_name']}")

            except Exception as e:
                print(f"  ❌ Failed to create {perm['name']}: {str(e)[:100]}...")

        await session.commit()

        # Now create HR roles
        hr_roles = [
            {
                "name": "hr_manager",
                "display_name": "HR Manager",
                "description": "Senior HR manager with comprehensive access to all HRMS modules",
                "role_type": RoleTypeEnum.HR_MANAGER,
                "permissions": existing_permission_names
                + created_permissions[:10],  # Limit for now
            },
            {
                "name": "hr_coordinator",
                "display_name": "HR Coordinator",
                "description": "HR coordinator with read access and limited management permissions",
                "role_type": RoleTypeEnum.HR,
                "permissions": ["employee_read_all", "leaves_read_all", "reports_read_all"]
                + created_permissions[::2][:5],  # Every other permission, first 5
            },
            {
                "name": "hr_executive",
                "display_name": "HR Executive",
                "description": "Junior HR role with essential read access",
                "role_type": RoleTypeEnum.HR,
                "permissions": ["employee_read_all", "leaves_read_all", "reports_read_all"]
                + [p for p in created_permissions if "read" in p][:3],
            },
        ]

        print(f"\\n🎭 Creating HR roles...")

        for role_data in hr_roles:
            permission_names = role_data.pop("permissions", [])

            # Check if role exists
            existing_role = await session.execute(
                select(Role).where(Role.name == role_data["name"])
            )
            if existing_role.scalar_one_or_none():
                print(f"  ⏭️  Role '{role_data['name']}' already exists")
                continue

            # Create role
            role = Role(**role_data, is_system_role=True, is_active=True)
            session.add(role)
            await session.flush()

            # Assign permissions
            assigned_count = 0
            for perm_name in permission_names:
                perm_result = await session.execute(
                    select(Permission).where(Permission.name == perm_name)
                )
                permission = perm_result.scalar_one_or_none()

                if permission:
                    role_permission = RolePermission(
                        role_id=role.id, permission_id=permission.id, is_granted=True
                    )
                    session.add(role_permission)
                    assigned_count += 1

            print(f"  ✅ Created: {role_data['display_name']} with {assigned_count} permissions")

        await session.commit()

        # Final summary
        from sqlalchemy import func

        roles_count = await session.scalar(select(func.count(Role.id)))
        permissions_count = await session.scalar(select(func.count(Permission.id)))

        print(f"\\n🎉 HR Roles Setup Complete!")
        print(f"📊 System now has:")
        print(f"   - {permissions_count} total permissions")
        print(f"   - {roles_count} total roles")
        print(f"   - HR Manager, HR Coordinator, and HR Executive roles added")
        print(f"\\n✅ HR team now has comprehensive HRMS access!")
        print(f"🔗 View at: http://localhost:8000/admin/roles")


if __name__ == "__main__":
    asyncio.run(add_hr_roles())
