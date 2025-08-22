#!/usr/bin/env python3
"""
Test the fixed approval handler directly
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.db.database import AsyncSessionLocal
from src.services.compoff_service import handle_compoff_credit_approval
from src.models.approval import ApprovalStatus
from sqlalchemy import select
from src.models.compoff import CompoffCreditRequest, CompOffBalance
from src.models.notification import Notification
from uuid import UUID
from datetime import datetime, date
from decimal import Decimal

EMPLOYEE_ID = "ee7476f5-a095-4019-a3b2-5835b0408018"
MANAGER_ID = "39c51e1f-46a0-42eb-8a07-bf7286632535"

async def test_approval_handler_with_fixed_model():
    """Test the approval handler with fixed CompOffBalance model"""
    print("🧪 Testing Approval Handler with Fixed Model")
    print("=" * 50)
    
    try:
        async with AsyncSessionLocal() as session:
            print("✅ Database connection established")
            
            # Get any pending credit request
            result = await session.execute(
                select(CompoffCreditRequest)
                .where(CompoffCreditRequest.employee_id == UUID(EMPLOYEE_ID))
                .where(CompoffCreditRequest.status == "PENDING")
                .order_by(CompoffCreditRequest.created_at.desc())
                .limit(1)
            )
            
            credit_request = result.scalar_one_or_none()
            
            if not credit_request:
                print("⚠️  No pending credit request found")
                print("   Creating a test credit request...")
                
                # Create a test credit request (this would normally be done by punch-out)
                from src.services.compoff_service import auto_generate_compoff_credit_request
                
                test_punch_in = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0, tzinfo=None)
                test_punch_out = datetime.now().replace(hour=17, minute=0, second=0, microsecond=0, tzinfo=None)
                
                credit_request = await auto_generate_compoff_credit_request(
                    session=session,
                    employee_id=UUID(EMPLOYEE_ID),
                    punch_in=test_punch_in,
                    punch_out=test_punch_out,
                    work_type="WO_SHIFT"
                )
                
                if not credit_request:
                    print("❌ Failed to create test credit request")
                    return False
                    
                print(f"✅ Created test credit request: {credit_request.id}")
            
            print(f"📋 Credit Request Details:")
            print(f"   - ID: {credit_request.id}")
            print(f"   - Amount: {credit_request.credit_amount}")
            print(f"   - Work Date: {credit_request.work_date}")
            print(f"   - Status: {credit_request.status}")
            print(f"   - Approval Request ID: {credit_request.approval_request_id}")
            
            print(f"\n🎯 Testing approval handler...")
            
            # Test the fixed approval handler
            await handle_compoff_credit_approval(
                session=session,
                approval_request_id=credit_request.approval_request_id,
                new_status=ApprovalStatus.APPROVED,
                approver_id=UUID(MANAGER_ID)
            )
            
            print("✅ Approval handler completed without errors!")
            
            # Verify results
            await session.refresh(credit_request)
            
            print(f"\n📊 Results:")
            print(f"   Credit Request Status: {credit_request.status}")
            print(f"   Approved At: {credit_request.approved_at}")
            print(f"   Approver: {credit_request.approver_id}")
            
            # Check if balance was created
            balance_result = await session.execute(
                select(CompOffBalance)
                .where(CompOffBalance.employee_id == UUID(EMPLOYEE_ID))
                .order_by(CompOffBalance.created_at.desc())
                .limit(1)
            )
            balance = balance_result.scalar_one_or_none()
            
            if balance:
                print(f"   ✅ CompOffBalance Created!")
                print(f"   - ID: {balance.id}")
                print(f"   - Available Credits: {balance.credits_available}")
                print(f"   - Expires On: {balance.expires_on}")
                print(f"   - Created At: {balance.created_at}")
                print(f"   - Updated At: {balance.updated_at}")
                
                if balance.created_at and balance.updated_at:
                    print(f"   ✅ Timestamps are auto-populated!")
                else:
                    print(f"   ❌ Timestamps are missing")
                    return False
            else:
                print(f"   ❌ No balance created")
                return False
            
            # Check notification
            notif_result = await session.execute(
                select(Notification)
                .where(Notification.recipient_id == UUID(EMPLOYEE_ID))
                .where(Notification.title.like('%Approved%'))
                .order_by(Notification.created_at.desc())
                .limit(1)
            )
            notification = notif_result.scalar_one_or_none()
            
            if notification:
                print(f"   ✅ Employee notification sent!")
                print(f"   - Title: {notification.title}")
                print(f"   - Type: {notification.notification_type}")
            else:
                print(f"   ❌ No approval notification found")
                return False
            
            return True
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("🚀 Testing Fixed CompOffBalance Model")
    print("After adding automatic timestamp handling")
    print()
    
    success = asyncio.run(test_approval_handler_with_fixed_model())
    
    if success:
        print(f"\n🎉 SUCCESS!")
        print(f"=" * 50)
        print(f"✅ CompOffBalance model timestamp fix is working!")
        print(f"✅ Approval workflow completes without database errors")
        print(f"✅ Automatic created_at/updated_at timestamps work correctly")
        print(f"✅ Employee receives approval notification")
        print(f"\n🎯 The comp-off workflow is now fully functional!")
    else:
        print(f"\n❌ Test failed - check error details above")
    
    return success

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)