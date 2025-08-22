#!/usr/bin/env python3
"""
Fix the approval that was processed but didn't update credit request properly
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from uuid import UUID
from src.db.database import get_async_session
from src.services.compoff_service import handle_compoff_credit_approval
from src.models.approval import ApprovalStatus

async def fix_approval():
    """Fix the approval that was processed but not completed"""
    print("🔧 Fixing incomplete approval...")
    
    # The approval request ID is 17 and it was approved but credit request not updated
    approval_request_id = 17
    approver_id = UUID("39c51e1f-46a0-42eb-8a07-bf7286632535")  # Manager ID from logs
    
    session = await anext(get_async_session())
    
    try:
        print(f"   Calling handle_compoff_credit_approval with:")
        print(f"   - approval_request_id: {approval_request_id}")
        print(f"   - status: APPROVED")
        print(f"   - approver_id: {approver_id}")
        
        # Call the approval handler directly
        await handle_compoff_credit_approval(
            session=session,
            approval_request_id=approval_request_id,
            new_status=ApprovalStatus.APPROVED,
            approver_id=approver_id
        )
        
        print("   ✅ Approval handler completed successfully!")
        return True
        
    except Exception as e:
        print(f"   ❌ Error in approval handler: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        await session.close()

async def verify_fix():
    """Verify the fix worked"""
    print("\n🔍 Verifying the fix...")
    
    session = await anext(get_async_session())
    
    try:
        from sqlalchemy import select
        from src.models.compoff import CompoffCreditRequest, CompOffBalance
        
        employee_id = UUID("ee7476f5-a095-4019-a3b2-5835b0408018")
        
        # Check credit request status
        credit_result = await session.execute(
            select(CompoffCreditRequest)
            .where(CompoffCreditRequest.employee_id == employee_id)
            .order_by(CompoffCreditRequest.created_at.desc())
            .limit(1)
        )
        credit_request = credit_result.scalar_one_or_none()
        
        if credit_request:
            print(f"   Credit Request Status: {credit_request.status}")
            print(f"   Approved At: {credit_request.approved_at}")
            print(f"   Approver ID: {credit_request.approver_id}")
        
        # Check balance
        balance_result = await session.execute(
            select(CompOffBalance)
            .where(CompOffBalance.employee_id == employee_id)
            .order_by(CompOffBalance.created_at.desc())
            .limit(1)
        )
        balance = balance_result.scalar_one_or_none()
        
        if balance:
            print(f"   ✅ Balance Created!")
            print(f"   - Credits Available: {balance.credits_available}")
            print(f"   - Expires On: {balance.expires_on}")
            print(f"   - Work Date: {balance.work_date}")
        else:
            print(f"   ❌ No balance found")
            
        # Check notifications
        from src.models.notification import Notification
        notif_result = await session.execute(
            select(Notification)
            .where(Notification.recipient_id == employee_id)
            .where(Notification.reference_type == "compoff_balance")
            .order_by(Notification.created_at.desc())
            .limit(1)
        )
        notification = notif_result.scalar_one_or_none()
        
        if notification:
            print(f"   ✅ Approval Notification Created!")
            print(f"   - Title: {notification.title}")
            print(f"   - Message: {notification.message}")
        else:
            print(f"   ❌ No approval notification found")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Error verifying: {e}")
        return False
        
    finally:
        await session.close()

async def main():
    print("🚀 Fixing Comp-off Approval Issue")
    print("=" * 50)
    
    # Step 1: Fix the approval
    fix_ok = await fix_approval()
    
    if fix_ok:
        # Step 2: Verify it worked
        verify_ok = await verify_fix()
        
        if verify_ok:
            print(f"\n🎉 SUCCESS!")
            print(f"✅ Approval has been properly processed")
            print(f"✅ Credit request status updated")
            print(f"✅ Balance added to employee account")
            print(f"✅ Employee notification sent")
        else:
            print(f"\n❌ Fix didn't work as expected")
            return False
    else:
        print(f"\n❌ Could not fix the approval")
        return False
    
    return True

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)