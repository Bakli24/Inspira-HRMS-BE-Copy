#!/usr/bin/env python3
"""
Test script to simulate and verify WO shift comp-off notifications
"""

import asyncio
from datetime import datetime, date, timedelta
from decimal import Decimal
from uuid import UUID
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.roster import RosterEntry
from src.models.punch import PunchRecord
from src.models.notification import Notification, NotificationCategory, NotificationType
from src.services.compoff_service import auto_generate_compoff_credit_request, get_work_type


async def test_wo_shift_notifications():
    """Test the complete flow of WO shift notifications"""
    
    async with AsyncSessionLocal() as session:
        print("\n" + "=" * 80)
        print("🧪 TESTING WO SHIFT COMP-OFF NOTIFICATIONS")
        print("=" * 80)
        
        # Find employee IEIPL2708
        employee_id_str = "IEIPL2708"
        print(f"\n1️⃣ Finding employee {employee_id_str}...")
        
        emp_result = await session.execute(
            select(Employee).where(Employee.employee_id == employee_id_str)
        )
        employee = emp_result.scalar_one_or_none()
        
        if not employee:
            print(f"❌ Employee {employee_id_str} not found!")
            return
        
        print(f"✅ Found: {employee.first_name} {employee.last_name}")
        
        # Check manager
        print(f"\n2️⃣ Checking manager assignment...")
        if not employee.manager_l1_id:
            print(f"❌ No manager assigned! This will prevent notifications.")
            print(f"   Please assign a manager first.")
            return
        
        mgr_result = await session.execute(
            select(Employee).where(Employee.id == employee.manager_l1_id)
        )
        manager = mgr_result.scalar_one_or_none()
        print(f"✅ Manager: {manager.first_name} {manager.last_name} ({manager.employee_id})")
        
        # Check today's roster
        today = date.today()
        print(f"\n3️⃣ Checking roster for {today}...")
        
        roster_result = await session.execute(
            select(RosterEntry).where(
                and_(
                    RosterEntry.employee_id == employee.id,
                    RosterEntry.roster_date == today
                )
            )
        )
        roster_entry = roster_result.scalar_one_or_none()
        
        if not roster_entry:
            print(f"⚠️ No roster entry for today")
        elif roster_entry.shift_code != 'WO':
            print(f"⚠️ Shift code is '{roster_entry.shift_code}', not 'WO'")
            print(f"   Comp-off only works for WO shifts")
        else:
            print(f"✅ WO shift found in roster")
        
        # Check if there's already a punch record for today
        print(f"\n4️⃣ Checking existing punch records...")
        
        punch_result = await session.execute(
            select(PunchRecord).where(
                and_(
                    PunchRecord.employee_id == employee.id,
                    PunchRecord.date == today
                )
            )
        )
        punch_record = punch_result.scalar_one_or_none()
        
        if punch_record and punch_record.punch_out:
            print(f"✅ Found completed punch record:")
            print(f"   Punch In: {punch_record.punch_in}")
            print(f"   Punch Out: {punch_record.punch_out}")
            print(f"   Total Hours: {punch_record.total_hours}")
            
            if punch_record.total_hours and punch_record.total_hours >= Decimal('4.0'):
                print(f"   ✅ Eligible for comp-off (>= 4 hours)")
            else:
                print(f"   ❌ Not eligible for comp-off (< 4 hours)")
        else:
            print(f"⚠️ No completed punch record for today")
        
        # Test notification creation
        print(f"\n5️⃣ Testing notification creation...")
        
        # Simulate a WO shift punch scenario
        test_punch_in = datetime.combine(today, datetime.strptime("09:00", "%H:%M").time())
        test_punch_out = datetime.combine(today, datetime.strptime("18:00", "%H:%M").time())
        
        # Check work type
        is_wo_shift = roster_entry and roster_entry.shift_code == 'WO'
        work_type = get_work_type(False, False, is_wo_shift)
        
        print(f"   Work Type: {work_type}")
        print(f"   Should create comp-off: {work_type != 'REGULAR'}")
        
        if work_type != 'REGULAR':
            print(f"\n6️⃣ Creating test comp-off request with notifications...")
            
            try:
                result = await auto_generate_compoff_credit_request(
                    session=session,
                    employee_id=employee.id,
                    punch_in=test_punch_in,
                    punch_out=test_punch_out,
                    work_type=work_type,
                    source_punch_id=punch_record.punch_id if punch_record else None
                )
                
                if result:
                    print(f"✅ Comp-off request created successfully!")
                    print(f"   Request ID: {result.id}")
                    print(f"   Credits: {result.credit_amount}")
                    print(f"   Approval ID: {result.approval_request_id}")
                    
                    # Check notifications
                    print(f"\n7️⃣ Verifying notifications...")
                    
                    # Check manager notification
                    mgr_notif = await session.execute(
                        select(Notification).where(
                            and_(
                                Notification.recipient_id == employee.manager_l1_id,
                                Notification.category == NotificationCategory.COMP_OFF,
                                Notification.approval_request_id == result.approval_request_id
                            )
                        )
                    )
                    mgr_notification = mgr_notif.scalar_one_or_none()
                    
                    if mgr_notification:
                        print(f"   ✅ Manager notification created:")
                        print(f"      Type: {mgr_notification.notification_type}")
                        print(f"      Title: {mgr_notification.title}")
                    else:
                        print(f"   ❌ Manager notification not found!")
                    
                    # Check employee notification
                    emp_notif = await session.execute(
                        select(Notification).where(
                            and_(
                                Notification.recipient_id == employee.id,
                                Notification.category == NotificationCategory.COMP_OFF,
                                Notification.reference_id == result.id
                            )
                        )
                    )
                    emp_notification = emp_notif.scalar_one_or_none()
                    
                    if emp_notification:
                        print(f"   ✅ Employee notification created:")
                        print(f"      Type: {emp_notification.notification_type}")
                        print(f"      Title: {emp_notification.title}")
                    else:
                        print(f"   ❌ Employee notification not found!")
                    
                else:
                    print(f"❌ Failed to create comp-off request")
                    
            except Exception as e:
                print(f"❌ Error: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"   ⚠️ Not eligible for comp-off (not a WO shift)")
        
        print("\n" + "=" * 80)
        print("TEST COMPLETE")
        print("=" * 80)


async def count_notifications():
    """Count notifications in the system"""
    
    async with AsyncSessionLocal() as session:
        # Count all comp-off notifications
        result = await session.execute(
            select(Notification).where(
                Notification.category == NotificationCategory.COMP_OFF
            )
        )
        notifications = result.scalars().all()
        
        print(f"\n📊 NOTIFICATION STATISTICS:")
        print(f"   Total comp-off notifications: {len(notifications)}")
        
        action_count = sum(1 for n in notifications if n.notification_type == NotificationType.ACTION)
        read_count = sum(1 for n in notifications if n.notification_type == NotificationType.READ)
        
        print(f"   Action notifications: {action_count}")
        print(f"   Read notifications: {read_count}")
        
        # Show recent notifications
        if notifications:
            print(f"\n   Recent notifications:")
            for notif in notifications[-5:]:
                print(f"      - {notif.created_at}: {notif.title}")


if __name__ == "__main__":
    print("\n🚀 WO SHIFT NOTIFICATION TEST SUITE")
    
    # Run test
    asyncio.run(test_wo_shift_notifications())
    
    # Count notifications
    asyncio.run(count_notifications())
