#!/usr/bin/env python3
"""
Test script to approve the comp-off request as manager
"""

import asyncio
from sqlalchemy import select
from src.db.database import AsyncSessionLocal
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.compoff import CompOff
from src.services.compoff_service import handle_approval_status_change

async def test_manager_approval():
    """Test manager approval of comp-off request"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Manager Approval of Comp-off Request")
            print("=" * 50)
            
            # Get the pending approval request
            approval_result = await session.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.id == 9,
                    ApprovalRequest.status == ApprovalStatus.PENDING
                )
            )
            approval_request = approval_result.scalar_one_or_none()
            
            if not approval_request:
                print("❌ Approval request ID 9 not found or not pending")
                return
                
            print(f"📋 Found approval request:")
            print(f"   ID: {approval_request.id}")
            print(f"   Requester: {approval_request.requester_id}")
            print(f"   Status: {approval_request.status}")
            
            import json
            request_data = json.loads(approval_request.request_data)
            print(f"   Credit: {request_data.get('credit')} day(s)")
            print(f"   Work Date: {request_data.get('work_date')}")
            print(f"   Hours: {request_data.get('hours_worked'):.2f}")
            
            # Check current comp-off balance before approval
            compoff_before_result = await session.execute(
                select(CompOff).where(CompOff.employee_id == approval_request.requester_id)
            )
            compoff_before = compoff_before_result.scalars().all()
            
            total_credit_before = sum(entry.credit for entry in compoff_before)
            print(f"\n💰 Comp-off Balance Before Approval: {total_credit_before} day(s) ({len(compoff_before)} entries)")
            
            # Simulate manager approval
            print(f"\n👨‍💼 Simulating manager approval...")
            
            await handle_approval_status_change(
                session=session,
                approval_request_id=approval_request.id,
                new_status=ApprovalStatus.APPROVED
            )
            
            print("✅ Approval processed successfully")
            
            # Check updated status
            updated_request_result = await session.execute(
                select(ApprovalRequest).where(ApprovalRequest.id == approval_request.id)
            )
            updated_request = updated_request_result.scalar_one_or_none()
            
            print(f"📊 Updated Request Status: {updated_request.status}")
            
            # Check comp-off balance after approval
            compoff_after_result = await session.execute(
                select(CompOff).where(CompOff.employee_id == approval_request.requester_id)
                .order_by(CompOff.date.desc())
            )
            compoff_after = compoff_after_result.scalars().all()
            
            total_credit_after = sum(entry.credit for entry in compoff_after)
            print(f"\n💰 Comp-off Balance After Approval: {total_credit_after} day(s) ({len(compoff_after)} entries)")
            
            if len(compoff_after) > len(compoff_before):
                latest_entry = compoff_after[0]
                print(f"✅ New comp-off credit added:")
                print(f"   Date: {latest_entry.date}")
                print(f"   Credit: {latest_entry.credit} day(s)")
                print(f"   Hours Worked: {latest_entry.hours_worked}")
                print(f"   Reason: {latest_entry.reason}")
                
            print(f"\n🎉 Manager approval test completed successfully!")
            print(f"📈 Credit Increase: {total_credit_after - total_credit_before} day(s)")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_manager_approval())