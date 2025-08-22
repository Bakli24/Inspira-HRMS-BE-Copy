#!/usr/bin/env python3
"""
Debug script to identify and fix comp-off notification issues for WO shift punch in/out
"""

import asyncio
from datetime import datetime, date
from uuid import UUID
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.roster import RosterEntry
from src.models.punch import PunchRecord
from src.models.compoff import CompoffCreditRequest
from src.models.notification import Notification, NotificationCategory, NotificationType
from src.models.approval import ApprovalRequest


async def debug_wo_shift_notifications():
    """Debug notifications for employee IEIPL2708 WO shift punches"""
    
    async with AsyncSessionLocal() as session:
        print("=" * 80)
        print("🔍 COMP-OFF NOTIFICATION DEBUGGING FOR WO SHIFT")
        print("=" * 80)
        
        # 1. Find the employee
        employee_id_str = "IEIPL2708"
        print(f"\n1. Searching for employee with ID: {employee_id_str}")
        
        employee_result = await session.execute(
            select(Employee).where(Employee.employee_id == employee_id_str)
        )
        employee = employee_result.scalar_one_or_none()
        
        if not employee:
            print(f"❌ Employee {employee_id_str} not found!")
            return
        
        print(f"✅ Found employee: {employee.first_name} {employee.last_name}")
        print(f"   UUID: {employee.id}")
        print(f"   Email: {employee.email}")
        
        # 2. Check manager assignment
        print(f"\n2. Checking manager assignment:")
        if employee.manager_l1_id:
            manager_result = await session.execute(
                select(Employee).where(Employee.id == employee.manager_l1_id)
            )
            manager = manager_result.scalar_one_or_none()
            if manager:
                print(f"✅ Manager L1: {manager.first_name} {manager.last_name} ({manager.employee_id})")
                print(f"   Manager UUID: {manager.id}")
            else:
                print(f"⚠️ Manager L1 ID exists but manager not found: {employee.manager_l1_id}")
        else:
            print(f"❌ No Manager L1 assigned! This is the root cause.")
            print(f"   Notifications require a manager to be assigned.")
        
        # 3. Check today's roster for WO shift
        today = date.today()
        print(f"\n3. Checking roster for {today}:")
        
        roster_result = await session.execute(
            select(RosterEntry).where(
                and_(
                    RosterEntry.employee_id == employee.id,
                    RosterEntry.roster_date == today
                )
            ).order_by(desc(RosterEntry.created_at))
        )
        roster_entry = roster_result.scalar_one_or_none()
        
        if roster_entry:
            print(f"✅ Roster entry found:")
            print(f"   Shift code: {roster_entry.shift_code}")
            print(f"   Is WO shift: {roster_entry.shift_code == 'WO'}")
            print(f"   Is week off: {roster_entry.is_week_off}")
        else:
            print(f"❌ No roster entry found for today")
        
        # 4. Check recent punch records
        print(f"\n4. Checking recent punch records:")
        
        punch_result = await session.execute(
            select(PunchRecord).where(
                and_(
                    PunchRecord.employee_id == employee.id,
                    PunchRecord.date >= date.today()
                )
            ).order_by(desc(PunchRecord.created_at)).limit(5)
        )
        punch_records = punch_result.scalars().all()
        
        if punch_records:
            for punch in punch_records:
                print(f"   📍 Date: {punch.date}")
                print(f"      Punch In: {punch.punch_in}")
                print(f"      Punch Out: {punch.punch_out}")
                print(f"      Total Hours: {punch.total_hours}")
                print(f"      Validation Notes: {punch.validation_notes}")
        else:
            print(f"   No recent punch records found")
        
        # 5. Check comp-off credit requests
        print(f"\n5. Checking comp-off credit requests:")
        
        credit_result = await session.execute(
            select(CompoffCreditRequest).where(
                CompoffCreditRequest.employee_id == employee.id
            ).order_by(desc(CompoffCreditRequest.created_at)).limit(5)
        )
        credit_requests = credit_result.scalars().all()
        
        if credit_requests:
            for credit in credit_requests:
                print(f"   💰 Work Date: {credit.work_date}")
                print(f"      Hours: {credit.hours_worked}")
                print(f"      Credits: {credit.credit_amount}")
                print(f"      Work Type: {credit.work_type}")
                print(f"      Status: {credit.status}")
                print(f"      Approval ID: {credit.approval_request_id}")
        else:
            print(f"   No comp-off credit requests found")
        
        # 6. Check notifications
        print(f"\n6. Checking notifications:")
        
        # Check for employee notifications
        emp_notif_result = await session.execute(
            select(Notification).where(
                and_(
                    Notification.recipient_id == employee.id,
                    Notification.category == NotificationCategory.COMP_OFF
                )
            ).order_by(desc(Notification.created_at)).limit(5)
        )
        emp_notifications = emp_notif_result.scalars().all()
        
        if emp_notifications:
            print(f"   Employee notifications:")
            for notif in emp_notifications:
                print(f"      📧 {notif.created_at}: {notif.title}")
                print(f"         Type: {notif.notification_type}")
        else:
            print(f"   No comp-off notifications for employee")
        
        # Check for manager notifications if manager exists
        if employee.manager_l1_id:
            mgr_notif_result = await session.execute(
                select(Notification).where(
                    and_(
                        Notification.recipient_id == employee.manager_l1_id,
                        Notification.category == NotificationCategory.COMP_OFF
                    )
                ).order_by(desc(Notification.created_at)).limit(5)
            )
            mgr_notifications = mgr_notif_result.scalars().all()
            
            if mgr_notifications:
                print(f"   Manager notifications:")
                for notif in mgr_notifications:
                    print(f"      📧 {notif.created_at}: {notif.title}")
                    print(f"         Type: {notif.notification_type}")
            else:
                print(f"   No comp-off notifications for manager")
        
        # 7. DIAGNOSIS SUMMARY
        print("\n" + "=" * 80)
        print("📊 DIAGNOSIS SUMMARY:")
        print("=" * 80)
        
        issues = []
        
        if not employee.manager_l1_id:
            issues.append("❌ CRITICAL: No manager assigned to employee")
            issues.append("   → Manager assignment is required for approval workflow")
            issues.append("   → Notifications cannot be sent without a manager")
        
        if roster_entry and roster_entry.shift_code != 'WO':
            issues.append(f"⚠️ Shift code is '{roster_entry.shift_code}', not 'WO'")
            issues.append("   → Only WO shifts trigger comp-off credit requests")
        
        if not roster_entry:
            issues.append("⚠️ No roster entry for today")
            issues.append("   → Roster entry with WO shift is required")
        
        if issues:
            print("\n🚨 ISSUES FOUND:")
            for issue in issues:
                print(issue)
        else:
            print("\n✅ Configuration appears correct!")
            print("   If notifications are still not working, check:")
            print("   1. The punch out has completed successfully")
            print("   2. Total hours worked is >= 4 hours")
            print("   3. Database commit is happening properly")
        
        # 8. RECOMMENDED FIXES
        print("\n" + "=" * 80)
        print("🔧 RECOMMENDED FIXES:")
        print("=" * 80)
        
        if not employee.manager_l1_id:
            print("\n1. ASSIGN A MANAGER:")
            print("   Run the following SQL to assign a manager:")
            print(f"   UPDATE employees SET manager_l1_id = '<manager_uuid>' WHERE employee_id = '{employee_id_str}';")
            print("\n   Or use the admin panel to assign a reporting manager.")
        
        if roster_entry and roster_entry.shift_code != 'WO':
            print("\n2. UPDATE ROSTER TO WO SHIFT:")
            print("   Ensure the roster has 'WO' as the shift code for days")
            print("   where comp-off should be earned.")
        
        print("\n3. VERIFY NOTIFICATION SERVICE:")
        print("   - Check if notification service is enabled")
        print("   - Verify database triggers are working")
        print("   - Check for any transaction rollbacks")


async def fix_manager_assignment(employee_id_str: str, manager_employee_id: str):
    """Fix manager assignment for an employee"""
    
    async with AsyncSessionLocal() as session:
        print(f"\n🔧 Fixing manager assignment for {employee_id_str}")
        
        # Find employee
        emp_result = await session.execute(
            select(Employee).where(Employee.employee_id == employee_id_str)
        )
        employee = emp_result.scalar_one_or_none()
        
        if not employee:
            print(f"❌ Employee {employee_id_str} not found")
            return
        
        # Find manager
        mgr_result = await session.execute(
            select(Employee).where(Employee.employee_id == manager_employee_id)
        )
        manager = mgr_result.scalar_one_or_none()
        
        if not manager:
            print(f"❌ Manager {manager_employee_id} not found")
            return
        
        # Update manager assignment
        employee.manager_l1_id = manager.id
        await session.commit()
        
        print(f"✅ Successfully assigned {manager.first_name} {manager.last_name} as manager")
        print(f"   for {employee.first_name} {employee.last_name}")


async def manually_create_notifications(employee_id_str: str, work_date: date):
    """Manually create notifications for a comp-off credit request"""
    
    async with AsyncSessionLocal() as session:
        print(f"\n📧 Manually creating notifications for {employee_id_str}")
        
        # Find employee
        emp_result = await session.execute(
            select(Employee).where(Employee.employee_id == employee_id_str)
        )
        employee = emp_result.scalar_one_or_none()
        
        if not employee:
            print(f"❌ Employee {employee_id_str} not found")
            return
        
        if not employee.manager_l1_id:
            print(f"❌ Employee has no manager assigned")
            return
        
        # Find comp-off credit request
        credit_result = await session.execute(
            select(CompoffCreditRequest).where(
                and_(
                    CompoffCreditRequest.employee_id == employee.id,
                    CompoffCreditRequest.work_date == work_date
                )
            )
        )
        credit_request = credit_result.scalar_one_or_none()
        
        if not credit_request:
            print(f"❌ No comp-off credit request found for {work_date}")
            return
        
        # Get manager details
        mgr_result = await session.execute(
            select(Employee).where(Employee.id == employee.manager_l1_id)
        )
        manager = mgr_result.scalar_one_or_none()
        
        # Create manager notification
        manager_notif = Notification(
            recipient_id=employee.manager_l1_id,
            notification_type=NotificationType.ACTION,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Credit Approval Required",
            message=f"{employee.first_name} {employee.last_name} worked {credit_request.hours_worked:.1f} hours on {work_date.strftime('%Y-%m-%d')} and earned {credit_request.credit_amount} comp-off credit(s). Please review and approve.",
            action_text="Review Approval",
            action_url=f"/approvals/inbox/{credit_request.approval_request_id}",
            reference_type="compoff_credit_request",
            reference_id=credit_request.id,
            approval_request_id=credit_request.approval_request_id
        )
        
        # Create employee notification
        employee_notif = Notification(
            recipient_id=employee.id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Credit Request Submitted",
            message=f"Your comp-off credit request for {credit_request.credit_amount} credit(s) from working on {work_date.strftime('%Y-%m-%d')} has been submitted for approval to {manager.first_name} {manager.last_name}.",
            reference_type="compoff_credit_request",
            reference_id=credit_request.id
        )
        
        session.add(manager_notif)
        session.add(employee_notif)
        await session.commit()
        
        print(f"✅ Successfully created notifications:")
        print(f"   - Manager notification for approval")
        print(f"   - Employee confirmation notification")


if __name__ == "__main__":
    import sys
    
    print("\n🚀 COMP-OFF NOTIFICATION DEBUGGER")
    print("=" * 80)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "fix-manager" and len(sys.argv) == 4:
            # Fix manager assignment
            asyncio.run(fix_manager_assignment(sys.argv[2], sys.argv[3]))
        elif sys.argv[1] == "create-notif" and len(sys.argv) == 4:
            # Manually create notifications
            work_date = datetime.strptime(sys.argv[3], "%Y-%m-%d").date()
            asyncio.run(manually_create_notifications(sys.argv[2], work_date))
        else:
            print("Usage:")
            print("  python debug_compoff_notifications.py                    # Debug notifications")
            print("  python debug_compoff_notifications.py fix-manager EMP_ID MGR_ID  # Fix manager")
            print("  python debug_compoff_notifications.py create-notif EMP_ID DATE   # Create notifications")
    else:
        # Run debug
        asyncio.run(debug_wo_shift_notifications())
