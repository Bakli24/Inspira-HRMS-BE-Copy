#!/usr/bin/env python3
"""
Test script for comp-off redemption approval workflow
"""

import asyncio
from datetime import datetime, timedelta, date
from uuid import UUID
from sqlalchemy import select
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.compoff import CompOff
from src.models.leave import LeaveApplication
from src.models.notification import Notification
from src.services.compoff_service import request_avail_compoff, handle_approval_status_change

async def test_compoff_redemption_flow():
    """Test the complete comp-off redemption approval flow"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Comp-Off Redemption Approval Flow")
            print("=" * 50)
            
            # 1. Get a test employee with comp-off balance
            employee_result = await session.execute(
                select(Employee).where(Employee.is_active == True).limit(1)
            )
            employee = employee_result.scalar_one_or_none()
            
            if not employee:
                print("❌ No active employees found in database")
                return
                
            print(f"👤 Test Employee: {employee.first_name} {employee.last_name} ({employee.employee_id})")
            
            # 2. Check existing comp-off balance
            compoff_result = await session.execute(
                select(CompOff).where(CompOff.employee_id == employee.id)
                .order_by(CompOff.date.desc())
                .limit(5)
            )
            compoff_entries = compoff_result.scalars().all()
            
            total_credit = sum(entry.credit for entry in compoff_entries)
            print(f"💰 Current comp-off balance: {total_credit} day(s) ({len(compoff_entries)} entries)")
            
            if total_credit == 0:
                print("⚠️  No comp-off balance available. Cannot test redemption.")
                return
            
            # 3. Request comp-off redemption
            start_date = date.today() + timedelta(days=7)  # Next week
            end_date = start_date  # Single day
            reason = "Personal work - family commitment"
            
            print(f"📅 Requesting comp-off for: {start_date.strftime('%Y-%m-%d')} ({start_date.strftime('%A')})")
            print(f"📝 Reason: {reason}")
            
            print(f"\n🎯 Creating comp-off redemption request...")
            
            approval_request = await request_avail_compoff(
                session=session,
                person_id=employee.id,
                start_date=start_date,
                end_date=end_date,
                reason=reason
            )
            
            if approval_request:
                print(f"✅ Comp-off redemption request created successfully")
                print(f"   Request ID: {approval_request.id}")
                print(f"   Status: {approval_request.status}")
                print(f"   Current Step: {approval_request.current_step}")
                
                import json
                request_data = json.loads(approval_request.request_data)
                print(f"   Total Days: {request_data.get('total_days')} day(s)")
                print(f"   Date Range: {request_data.get('start_date')} to {request_data.get('end_date')}")
            else:
                print("❌ Failed to create comp-off redemption request")
                return
                
            # 4. Check notifications created
            notification_result = await session.execute(
                select(Notification)
                .where(
                    Notification.reference_type.in_(["compoff_redemption", "compoff_redemption_request"]),
                    Notification.created_at > datetime.utcnow() - timedelta(minutes=5)
                )
                .order_by(Notification.created_at.desc())
                .limit(10)
            )
            notifications = notification_result.scalars().all()
            
            print(f"\n🔔 Notifications created: {len(notifications)}")
            for notif in notifications:
                print(f"   → {notif.recipient_id}: {notif.title} ({notif.notification_type})")
                
            # 5. Simulate manager approval
            print(f"\n👨‍💼 Simulating manager approval...")
            
            try:
                await handle_approval_status_change(
                    session=session,
                    approval_request_id=approval_request.id,
                    new_status=ApprovalStatus.APPROVED
                )
                
                print("✅ Manager approval processed")
                
                # Check if leave application was created
                leave_result = await session.execute(
                    select(LeaveApplication).where(LeaveApplication.employee_id == employee.id)
                    .order_by(LeaveApplication.created_at.desc())
                    .limit(1)
                )
                leave_entry = leave_result.scalar_one_or_none()
                
                if leave_entry:
                    print(f"📝 Leave application created:")
                    print(f"   Leave Type: {leave_entry.leave_type}")
                    print(f"   Start Date: {leave_entry.start_date}")
                    print(f"   End Date: {leave_entry.end_date}")
                    print(f"   Status: {leave_entry.status}")
                    print(f"   Total Days: {leave_entry.total_days}")
                else:
                    print("⚠️  No leave application found")
                    
                # Check updated comp-off balance
                updated_compoff_result = await session.execute(
                    select(CompOff).where(CompOff.employee_id == employee.id)
                    .order_by(CompOff.date.desc())
                    .limit(5)
                )
                updated_compoff_entries = updated_compoff_result.scalars().all()
                updated_total_credit = sum(entry.credit for entry in updated_compoff_entries)
                
                print(f"💰 Updated comp-off balance: {updated_total_credit} day(s) (reduction: {total_credit - updated_total_credit})")
                    
                # Check final notifications
                final_notifications = await session.execute(
                    select(Notification)
                    .where(
                        Notification.recipient_id == employee.id,
                        Notification.title.like("%Comp-Off Redemption Approved%")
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
                
            print(f"\n🎉 Comp-off redemption approval workflow test completed!")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_compoff_redemption_flow())