#!/usr/bin/env python3
"""
Comprehensive test script to verify that the development setup works correctly.
This will catch any schema mismatches, enum issues, or missing columns.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from src.db.database import get_async_session, async_engine
from src.models.rbac import Role, Permission, RolePermission
from src.models.employee import Employee
from src.models.shift import Shift
from src.models.location import Location
from src.models.project import Project
from src.models.country import Country

async def test_database_schema():
    """Test that all models can be queried without schema errors"""
    print("🧪 Testing database schema compatibility...")
    
    async with AsyncSession(async_engine) as session:
        try:
            # Test Employee model
            result = await session.execute(select(func.count(Employee.id)))
            employee_count = result.scalar()
            print(f"✅ Employee model: {employee_count} records")
            
            # Test Role model
            result = await session.execute(select(func.count(Role.id)))
            role_count = result.scalar()
            print(f"✅ Role model: {role_count} records")
            
            # Test Permission model  
            result = await session.execute(select(func.count(Permission.id)))
            permission_count = result.scalar()
            print(f"✅ Permission model: {permission_count} records")
            
            # Test RolePermission model
            result = await session.execute(select(func.count(RolePermission.id)))
            role_permission_count = result.scalar()
            print(f"✅ RolePermission model: {role_permission_count} records")
            
            # Test Shift model (this was failing before)
            result = await session.execute(select(func.count(Shift.id)))
            shift_count = result.scalar()
            print(f"✅ Shift model: {shift_count} records")
            
            # Test Location model
            result = await session.execute(select(func.count(Location.id)))
            location_count = result.scalar()
            print(f"✅ Location model: {location_count} records")
            
            # Test Project model
            result = await session.execute(select(func.count(Project.id)))
            project_count = result.scalar()
            print(f"✅ Project model: {project_count} records")
            
            # Test Country model
            result = await session.execute(select(func.count(Country.id)))
            country_count = result.scalar()
            print(f"✅ Country model: {country_count} records")
            
        except Exception as e:
            print(f"❌ Database schema test failed: {e}")
            return False
    
    return True

async def test_enum_values():
    """Test that enum values are correctly stored and retrievable"""
    print("🧪 Testing enum value compatibility...")
    
    async with AsyncSession(async_engine) as session:
        try:
            # Test permission enum values
            result = await session.execute(
                select(Permission.action, func.count(Permission.id))
                .group_by(Permission.action)
            )
            permission_actions = result.all()
            print(f"✅ Permission actions found: {[str(action) for action, count in permission_actions]}")
            
            # Test permission modules
            result = await session.execute(
                select(Permission.module, func.count(Permission.id))
                .group_by(Permission.module)
            )
            permission_modules = result.all()
            print(f"✅ Permission modules found: {[str(module) for module, count in permission_modules]}")
            
            # Test role types
            result = await session.execute(
                select(Role.role_type, func.count(Role.id))
                .group_by(Role.role_type)
            )
            role_types = result.all()
            print(f"✅ Role types found: {[str(role_type) for role_type, count in role_types]}")
            
        except Exception as e:
            print(f"❌ Enum value test failed: {e}")
            return False
    
    return True

async def test_admin_functionality():
    """Test that admin users can be loaded correctly"""
    print("🧪 Testing admin user functionality...")
    
    async with AsyncSession(async_engine) as session:
        try:
            # Find admin users
            result = await session.execute(
                select(Employee)
                .where(Employee.is_admin == True)
                .where(Employee.is_active == True)
            )
            admin_users = result.scalars().all()
            print(f"✅ Found {len(admin_users)} admin users")
            
            if admin_users:
                admin = admin_users[0]
                print(f"✅ Sample admin: {admin.email} ({admin.full_name})")
            
        except Exception as e:
            print(f"❌ Admin functionality test failed: {e}")
            return False
    
    return True

async def test_foreign_key_relationships():
    """Test that foreign key relationships work correctly"""
    print("🧪 Testing foreign key relationships...")
    
    async with AsyncSession(async_engine) as session:
        try:
            # Test employee-role relationships
            result = await session.execute(
                select(Employee)
                .where(Employee.is_admin == True)
                .limit(1)
            )
            admin = result.scalar_one_or_none()
            
            if admin:
                # Test accessing department relationship
                if admin.department_id:
                    print(f"✅ Employee-Department relationship: {admin.department.name if admin.department else 'No department'}")
                
                # Test accessing location relationship  
                if admin.base_location_id:
                    print(f"✅ Employee-Location relationship: {admin.base_location.name if admin.base_location else 'No location'}")
            
            # Test role-permission relationships
            result = await session.execute(
                select(Role)
                .limit(1)
            )
            role = result.scalar_one_or_none()
            
            if role:
                print(f"✅ Role found: {role.name}")
                # Test accessing role permissions
                role_permissions = role.role_permissions
                print(f"✅ Role-Permission relationship: {len(role_permissions)} permissions")
            
        except Exception as e:
            print(f"❌ Foreign key relationship test failed: {e}")
            return False
    
    return True

async def main():
    """Run comprehensive tests"""
    print("=" * 60)
    print("🚀 HRMS Database Schema Comprehensive Test")
    print("=" * 60)
    
    tests = [
        ("Database Schema", test_database_schema),
        ("Enum Values", test_enum_values),
        ("Admin Functionality", test_admin_functionality),
        ("Foreign Key Relationships", test_foreign_key_relationships),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n📋 Running {test_name} Test...")
        try:
            result = await test_func()
            results.append((test_name, result))
            if result:
                print(f"✅ {test_name} Test: PASSED")
            else:
                print(f"❌ {test_name} Test: FAILED")
        except Exception as e:
            print(f"❌ {test_name} Test: FAILED with exception: {e}")
            results.append((test_name, False))
    
    print("\n" + "=" * 60)
    print("📊 Test Results Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{test_name:<25} {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! The database schema is correctly set up.")
        return 0
    else:
        print("⚠️  Some tests failed. Check the issues above.")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)