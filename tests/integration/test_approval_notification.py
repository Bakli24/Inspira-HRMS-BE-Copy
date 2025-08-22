#!/usr/bin/env python3
"""
Test script to approve the request and check approval notification
"""

import asyncio
from sqlalchemy import select, text, desc
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.services.compoff_service import handle_approval_status_change

async def test_approval_notification():
    """Test approval notification with approver name"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Approval Notification with Approver Name")
            print("=" * 50)
            
            # Get the latest pending approval request for IEIPL2708
            employee_result = await session.execute(
                select(Employee).where(Employee.employee_id == 'IEIPL2708')
            )
            employee = employee_result.scalar_one_or_none()
            
            if not employee:
                print("❌ Employee IEIPL2708 not found")
                return
            
            # Get manager details
            manager_result = await session.execute(
                select(Employee).where(Employee.employee_id == 'IEIPL2573')
            )
            manager = manager_result.scalar_one_or_none()
            
            if not manager:
                print("❌ Manager IEIPL2573 not found")
                return
            
            print(f"👤 Employee: {employee.first_name} {employee.last_name}")
            print(f"👨‍💼 Manager: {manager.first_name} {manager.last_name}")
            
            # Find the latest pending approval request
            approval_result = await session.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.requester_id == employee.id,
                    ApprovalRequest.status == ApprovalStatus.PENDING
                )
                .order_by(desc(ApprovalRequest.created_at))
                .limit(1)
            )
            approval_request = approval_result.scalar_one_or_none()
            
            if not approval_request:
                print("❌ No pending approval request found")
                return
            
            print(f"📋 Found approval request ID: {approval_request.id}")
            
            import json
            request_data = json.loads(approval_request.request_data)
            print(f"   Work Date: {request_data.get('work_date')}")
            print(f"   Credit: {request_data.get('credit')} day(s)")
            
            # Approve the request with manager as approver
            print(f"\n👨‍💼 Approving request as manager ({manager.first_name} {manager.last_name})...")
            
            await handle_approval_status_change(
                session=session,
                approval_request_id=approval_request.id,
                new_status=ApprovalStatus.APPROVED,
                approver_id=manager.id  # Pass manager ID as approver
            )
            
            print("✅ Approval processed")
            
            # Check the approval notification
            await asyncio.sleep(0.5)  # Wait for notification to be created
            
            notification_result = await session.execute(
                text("""
                    SELECT title, message, created_at 
                    FROM notifications 
                    WHERE recipient_id = :employee_id
                    AND title = 'Comp-Off Credit Approved'
                    ORDER BY created_at DESC 
                    LIMIT 1
                """),
                {"employee_id": employee.id}
            )
            notification = notification_result.fetchone()
            
            if notification:
                title, message, created_at = notification
                print(f"\n📧 Approval Notification:")
                print(f"   Title: {title}")
                print(f"   Created: {created_at}")
                print(f"   Message: {message}")
                
                # Check if approver name is included
                manager_full_name = f"{manager.first_name} {manager.last_name}"
                if manager_full_name in message:
                    print(f"   ✅ SUCCESS: Approver name '{manager_full_name}' found in message!")
                else:
                    print(f"   ❌ ISSUE: Approver name '{manager_full_name}' not found")
                    
                # Check for "approved by" text
                if "approved by" in message:
                    print(f"   ✅ SUCCESS: 'approved by' text found in message!")
                else:
                    print(f"   ❌ ISSUE: 'approved by' text not found in message")
                    
            else:
                print("❌ No approval notification found")
            
            print(f"\n🎉 Approval notification test completed!")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_approval_notification())