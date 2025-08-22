#!/usr/bin/env python3
"""
Sync employee boolean flags (is_hr, is_admin, is_manager) with their assigned RBAC roles.
This script should be run after implementing the role flag sync functionality to update existing data.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.db.database import get_async_session
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role
from src.core.enums import RoleTypeEnum
from sqlalchemy import select
from sqlalchemy.orm import selectinload


async def sync_employee_role_flags(employee: Employee, session):
    """Sync employee boolean flags based on assigned roles"""
    
    # Get all active roles for the employee
    result = await session.execute(
        select(Role)
        .join(EmployeeRole, Role.id == EmployeeRole.role_id)
        .where(EmployeeRole.employee_id == employee.id)
        .where(EmployeeRole.is_active == True)
        .where(Role.is_active == True)
    )
    active_roles = result.scalars().all()
    
    # Store old values for comparison
    old_is_hr = employee.is_hr
    old_is_admin = employee.is_admin
    old_is_manager = employee.is_manager
    
    # Reset all flags to False
    employee.is_hr = False
    employee.is_admin = False 
    employee.is_manager = False
    
    # Set flags based on assigned roles
    for role in active_roles:
        if role.role_type in [RoleTypeEnum.HR, RoleTypeEnum.HR_MANAGER]:
            employee.is_hr = True
        if role.role_type in [RoleTypeEnum.ADMIN, RoleTypeEnum.SUPER_ADMIN]:
            employee.is_admin = True
        if role.role_type in [RoleTypeEnum.MANAGER, RoleTypeEnum.DEPARTMENT_HEAD, RoleTypeEnum.TEAM_LEAD, RoleTypeEnum.HR_MANAGER]:
            employee.is_manager = True
    
    # Check if flags changed
    changed = (
        old_is_hr != employee.is_hr or 
        old_is_admin != employee.is_admin or 
        old_is_manager != employee.is_manager
    )
    
    if changed:
        session.add(employee)
        print(f"  Updated {employee.full_name} ({employee.employee_id}): "
              f"HR: {old_is_hr}→{employee.is_hr}, "
              f"Admin: {old_is_admin}→{employee.is_admin}, "
              f"Manager: {old_is_manager}→{employee.is_manager}")
        return True
    else:
        print(f"  No changes needed for {employee.full_name} ({employee.employee_id})")
        return False


async def sync_all_employee_role_flags():
    """Sync role flags for all employees with role assignments"""
    
    print("🔄 Syncing employee role flags with RBAC assignments...")
    print("=" * 60)
    
    async for session in get_async_session():
        try:
            # Get all employees who have role assignments
            result = await session.execute(
                select(Employee)
                .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
                .where(EmployeeRole.is_active == True)
                .distinct()
            )
            employees_with_roles = result.scalars().all()
            
            print(f"Found {len(employees_with_roles)} employees with role assignments")
            print()
            
            updated_count = 0
            
            for employee in employees_with_roles:
                # Show current roles
                role_result = await session.execute(
                    select(Role)
                    .join(EmployeeRole, Role.id == EmployeeRole.role_id)
                    .where(EmployeeRole.employee_id == employee.id)
                    .where(EmployeeRole.is_active == True)
                    .where(Role.is_active == True)
                )
                roles = role_result.scalars().all()
                role_names = [f"{role.display_name} ({role.role_type})" for role in roles]
                
                print(f"📋 {employee.full_name} ({employee.employee_id})")
                print(f"   Assigned roles: {', '.join(role_names) if role_names else 'None'}")
                
                # Sync flags
                if await sync_employee_role_flags(employee, session):
                    updated_count += 1
                print()
            
            # Commit all changes
            await session.commit()
            
            print("=" * 60)
            print(f"✅ Sync completed successfully!")
            print(f"   - Total employees processed: {len(employees_with_roles)}")
            print(f"   - Employees updated: {updated_count}")
            print(f"   - No changes needed: {len(employees_with_roles) - updated_count}")
            
            # Also check employees without any roles
            all_employees_result = await session.execute(select(Employee).where(Employee.is_active == True))
            all_employees = all_employees_result.scalars().all()
            
            employees_without_roles = []
            for emp in all_employees:
                has_roles_result = await session.execute(
                    select(EmployeeRole)
                    .where(EmployeeRole.employee_id == emp.id)
                    .where(EmployeeRole.is_active == True)
                )
                if not has_roles_result.scalar_one_or_none():
                    if emp.is_hr or emp.is_admin or emp.is_manager:
                        employees_without_roles.append(emp)
            
            if employees_without_roles:
                print(f"\n⚠️  Warning: Found {len(employees_without_roles)} employees with privilege flags but no roles:")
                for emp in employees_without_roles:
                    print(f"   - {emp.full_name} ({emp.employee_id}): "
                          f"HR={emp.is_hr}, Admin={emp.is_admin}, Manager={emp.is_manager}")
                print("   Consider assigning appropriate roles to these employees.")
            
            break
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error during sync: {str(e)}")
            raise


async def main():
    """Main function"""
    try:
        await sync_all_employee_role_flags()
    except Exception as e:
        print(f"❌ Script failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    print("🔄 Employee Role Flag Sync Utility")
    print("This script syncs employee boolean flags with RBAC role assignments")
    print()
    
    confirm = input("Do you want to continue? (y/N): ").strip().lower()
    if confirm != 'y':
        print("Cancelled.")
        sys.exit(0)
    
    print()
    asyncio.run(main())