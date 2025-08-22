#!/usr/bin/env python3
"""
Test script to simulate weekend comp-off approval workflow
"""

import asyncio
from datetime import datetime, timedelta, date
from uuid import UUID
from sqlalchemy import select
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.compoff import CompOff
from src.models.notification import Notification
from src.services.compoff_service import auto_generate_compoff, handle_approval_status_change

async def test_weekend_compoff_flow():
    """Test the complete weekend comp-off approval flow"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Weekend Comp-Off Approval Flow")
            print("=" * 50)
            
            # 1. Get a test employee
            employee_result = await session.execute(
                select(Employee).where(Employee.is_active == True).limit(1)
            )
            employee = employee_result.scalar_one_or_none()
            
            if not employee:
                print("❌ No active employees found in database")
                return
                
            print(f"👤 Test Employee: {employee.first_name} {employee.last_name} ({employee.employee_id})")
            
            # 2. Simulate weekend work (last Saturday)
            today = date.today()
            # Find the most recent Saturday
            days_since_saturday = (today.weekday() + 2) % 7  # 0=Mon, 6=Sun
            last_saturday = today - timedelta(days=days_since_saturday)
            
            # If today is Saturday, use today
            if today.weekday() == 5:  # Saturday
                last_saturday = today
            
            print(f"📅 Simulating weekend work on: {last_saturday.strftime('%Y-%m-%d %A')}")
            
            # Create punch times (9 AM to 6 PM = 9 hours)
            punch_in = datetime.combine(last_saturday, datetime.min.time().replace(hour=9))
            punch_out = datetime.combine(last_saturday, datetime.min.time().replace(hour=18))
            
            print(f"⏰ Work Hours: {punch_in.strftime('%H:%M')} - {punch_out.strftime('%H:%M')} ({(punch_out - punch_in).total_seconds() / 3600} hours)")
            
            # 3. Create comp-off approval request
            print(f"\n🎯 Creating comp-off approval request...")
            
            result = await auto_generate_compoff(
                session=session,
                person_id=employee.id,
                punch_in=punch_in,
                punch_out=punch_out
            )
            
            if result:
                print(f"✅ Comp-off approval request created successfully")
                print(f"   Workflow: {result.name} ({result.approval_type})")
            else:
                print("❌ Failed to create comp-off approval request")
                return
                
            # 4. Check if approval request was created
            approval_result = await session.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.requester_id == employee.id,
                    ApprovalRequest.entity_type == "compoff",
                    ApprovalRequest.status == ApprovalStatus.PENDING
                )
                .order_by(ApprovalRequest.created_at.desc())
                .limit(1)
            )
            approval_request = approval_result.scalar_one_or_none()
            
            if approval_request:
                print(f"📋 Approval request created: ID {approval_request.id}")
                print(f"   Status: {approval_request.status}")
                print(f"   Current Step: {approval_request.current_step}")
                
                import json
                request_data = json.loads(approval_request.request_data)
                print(f"   Credit: {request_data.get('credit')} day(s)")
                print(f"   Work Date: {request_data.get('work_date')}")
            else:
                print("❌ No approval request found")
                return
                
            # 5. Check notifications created
            notification_result = await session.execute(
                select(Notification)
                .where(
                    Notification.reference_type.in_(["compoff_approval", "compoff_request"]),
                    Notification.created_at > datetime.utcnow() - timedelta(minutes=5)
                )
                .order_by(Notification.created_at.desc())
                .limit(10)
            )
            notifications = notification_result.scalars().all()
            
            print(f"\n🔔 Notifications created: {len(notifications)}")
            for notif in notifications:
                print(f"   → {notif.recipient_id}: {notif.title} ({notif.notification_type})")
                
            # 6. Simulate manager approval
            print(f"\n👨‍💼 Simulating manager approval...")
            
            try:
                await handle_approval_status_change(
                    session=session,
                    approval_request_id=approval_request.id,
                    new_status=ApprovalStatus.APPROVED
                )
                
                print("✅ Manager approval processed")
                
                # Check if comp-off credit was added to balance
                compoff_result = await session.execute(
                    select(CompOff).where(CompOff.employee_id == employee.id)
                    .order_by(CompOff.id.desc())
                    .limit(1)
                )
                compoff_entry = compoff_result.scalar_one_or_none()
                
                if compoff_entry:
                    print(f"💰 Comp-off credit added to balance:")
                    print(f"   Date: {compoff_entry.date}")
                    print(f"   Credit: {compoff_entry.credit} day(s)")
                    print(f"   Hours Worked: {compoff_entry.hours_worked}")
                    print(f"   Reason: {compoff_entry.reason}")
                else:
                    print("⚠️  No comp-off credit found in balance")
                    
                # Check final notifications
                final_notifications = await session.execute(
                    select(Notification)
                    .where(
                        Notification.recipient_id == employee.id,
                        Notification.title.like("%Comp-Off Credit Approved%")
                    )
                    .order_by(Notification.created_at.desc())
                    .limit(1)
                )
                final_notif = final_notifications.scalar_one_or_none()
                
                if final_notif:
                    print(f"📢 Employee notification sent: {final_notif.title}")
                else:
                    print("⚠️  No approval notification found for employee")
                    
            except Exception as e:
                print(f"❌ Manager approval failed: {e}")
                import traceback
                traceback.print_exc()
                
            print(f"\n🎉 Weekend comp-off approval workflow test completed!")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_weekend_compoff_flow())