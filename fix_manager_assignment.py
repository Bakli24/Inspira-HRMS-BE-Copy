#!/usr/bin/env python3
"""
Script to ensure employee IEIPL2708 has a manager assigned for comp-off notifications
"""

import asyncio
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models.employee import Employee


async def ensure_manager_assignment():
    """Ensure IEIPL2708 has a manager assigned"""
    
    async with AsyncSessionLocal() as session:
        print("\n" + "=" * 80)
        print("🔧 ENSURING MANAGER ASSIGNMENT FOR COMP-OFF NOTIFICATIONS")
        print("=" * 80)
        
        # Find employee
        employee_id_str = "IEIPL2708"
        emp_result = await session.execute(
            select(Employee).where(Employee.employee_id == employee_id_str)
        )
        employee = emp_result.scalar_one_or_none()
        
        if not employee:
            print(f"❌ Employee {employee_id_str} not found!")
            return
        
        print(f"\n✅ Found employee: {employee.first_name} {employee.last_name}")
        print(f"   UUID: {employee.id}")
        print(f"   Email: {employee.email}")
        
        # Check current manager
        if employee.manager_l1_id:
            mgr_result = await session.execute(
                select(Employee).where(Employee.id == employee.manager_l1_id)
            )
            manager = mgr_result.scalar_one_or_none()
            if manager:
                print(f"\n✅ Manager already assigned:")
                print(f"   Name: {manager.first_name} {manager.last_name}")
                print(f"   Employee ID: {manager.employee_id}")
                print(f"   Email: {manager.email}")
                print(f"\n✅ No action needed - notifications should work!")
                return
            else:
                print(f"\n⚠️ Manager ID exists but manager not found: {employee.manager_l1_id}")
        else:
            print(f"\n❌ No manager assigned!")
        
        # Find a suitable manager (look for HR or admin users)
        print(f"\n🔍 Finding suitable managers...")
        
        # First try to find HR users
        hr_result = await session.execute(
            select(Employee).where(
                and_(
                    Employee.is_hr == True,
                    Employee.id != employee.id,
                    Employee.is_active == True
                )
            ).limit(5)
        )
        hr_users = hr_result.scalars().all()
        
        if hr_users:
            print(f"\n📋 Available HR users who can be assigned as manager:")
            for i, hr in enumerate(hr_users, 1):
                print(f"   {i}. {hr.first_name} {hr.last_name} ({hr.employee_id})")
            
            # Auto-assign the first HR user
            selected_manager = hr_users[0]
            print(f"\n🔧 Auto-assigning first HR user as manager...")
            
            employee.manager_l1_id = selected_manager.id
            await session.commit()
            
            print(f"\n✅ SUCCESS! Manager assigned:")
            print(f"   Name: {selected_manager.first_name} {selected_manager.last_name}")
            print(f"   Employee ID: {selected_manager.employee_id}")
            print(f"   Email: {selected_manager.email}")
            print(f"\n✅ Comp-off notifications will now work!")
            
        else:
            # Try to find admin users
            admin_result = await session.execute(
                select(Employee).where(
                    and_(
                        Employee.is_admin == True,
                        Employee.id != employee.id,
                        Employee.is_active == True
                    )
                ).limit(5)
            )
            admin_users = admin_result.scalars().all()
            
            if admin_users:
                print(f"\n📋 Available Admin users who can be assigned as manager:")
                for i, admin in enumerate(admin_users, 1):
                    print(f"   {i}. {admin.first_name} {admin.last_name} ({admin.employee_id})")
                
                # Auto-assign the first admin user
                selected_manager = admin_users[0]
                print(f"\n🔧 Auto-assigning first Admin user as manager...")
                
                employee.manager_l1_id = selected_manager.id
                await session.commit()
                
                print(f"\n✅ SUCCESS! Manager assigned:")
                print(f"   Name: {selected_manager.first_name} {selected_manager.last_name}")
                print(f"   Employee ID: {selected_manager.employee_id}")
                print(f"   Email: {selected_manager.email}")
                print(f"\n✅ Comp-off notifications will now work!")
                
            else:
                # Find any other active employee to be manager
                other_result = await session.execute(
                    select(Employee).where(
                        and_(
                            Employee.id != employee.id,
                            Employee.is_active == True
                        )
                    ).limit(5)
                )
                other_users = other_result.scalars().all()
                
                if other_users:
                    print(f"\n📋 Available employees who can be assigned as manager:")
                    for i, other in enumerate(other_users, 1):
                        print(f"   {i}. {other.first_name} {other.last_name} ({other.employee_id})")
                    
                    # Auto-assign the first user
                    selected_manager = other_users[0]
                    print(f"\n🔧 Auto-assigning first employee as manager...")
                    
                    employee.manager_l1_id = selected_manager.id
                    await session.commit()
                    
                    print(f"\n✅ SUCCESS! Manager assigned:")
                    print(f"   Name: {selected_manager.first_name} {selected_manager.last_name}")
                    print(f"   Employee ID: {selected_manager.employee_id}")
                    print(f"   Email: {selected_manager.email}")
                    print(f"\n✅ Comp-off notifications will now work!")
                else:
                    print(f"\n❌ No suitable managers found in the system!")
                    print(f"   Please create at least one other active employee to act as manager.")


if __name__ == "__main__":
    asyncio.run(ensure_manager_assignment())
