#!/usr/bin/env python3
"""
Restore comp-off balance for testing by creating a new credit entry
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.db.database import AsyncSessionLocal
from src.services.compoff_service import auto_generate_compoff_credit_request, handle_compoff_credit_approval
from src.models.approval import ApprovalStatus
from sqlalchemy import select
from src.models.compoff import CompOffBalance
from uuid import UUID
from datetime import datetime, date, timedelta

EMPLOYEE_ID = "ee7476f5-a095-4019-a3b2-5835b0408018"
MANAGER_ID = "39c51e1f-46a0-42eb-8a07-bf7286632535"

async def check_current_balance():
    """Check current comp-off balance"""
    print("🔍 Checking current comp-off balance...")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(CompOffBalance)
            .where(CompOffBalance.employee_id == UUID(EMPLOYEE_ID))
            .where(CompOffBalance.is_active == True)
        )
        balances = result.scalars().all()
        
        total_available = sum(b.credits_available for b in balances)
        total_used = sum(b.credits_used for b in balances)
        total_earned = sum(b.credits_earned for b in balances)
        
        print(f"   Current balance:")
        print(f"   - Total Earned: {total_earned}")
        print(f"   - Total Used: {total_used}")
        print(f"   - Available: {total_available}")
        print(f"   - Balance records: {len(balances)}")
        
        for balance in balances:
            print(f"     * {balance.work_date}: {balance.credits_available} available, expires {balance.expires_on}")
        
        return total_available

async def create_new_compoff_credit():
    """Create a new comp-off credit for testing"""
    print("\n💰 Creating new comp-off credit...")
    
    async with AsyncSessionLocal() as session:
        # Create a test credit request for yesterday's work (to avoid duplicate date issue)
        test_work_date = date.today() - timedelta(days=1)
        test_punch_in = datetime.combine(test_work_date, datetime.min.time().replace(hour=9))
        test_punch_out = datetime.combine(test_work_date, datetime.min.time().replace(hour=18))  # 9 hours for 1.0 credit
        
        # Create credit request
        credit_request = await auto_generate_compoff_credit_request(
            session=session,
            employee_id=UUID(EMPLOYEE_ID),
            punch_in=test_punch_in,
            punch_out=test_punch_out,
            work_type="WO_SHIFT"
        )
        
        if credit_request:
            print(f"   ✅ Created credit request: {credit_request.id}")
            print(f"   - Credit amount: {credit_request.credit_amount}")
            print(f"   - Work date: {credit_request.work_date}")
            print(f"   - Approval request ID: {credit_request.approval_request_id}")
            
            # Auto-approve it immediately
            print(f"\n🎯 Auto-approving credit request...")
            await handle_compoff_credit_approval(
                session=session,
                approval_request_id=credit_request.approval_request_id,
                new_status=ApprovalStatus.APPROVED,
                approver_id=UUID(MANAGER_ID)
            )
            
            print(f"   ✅ Credit approved and balance added!")
            return True
        else:
            print(f"   ❌ Failed to create credit request")
            return False

async def verify_new_balance():
    """Verify the new balance"""
    print(f"\n✅ Verifying updated balance...")
    
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(CompOffBalance)
            .where(CompOffBalance.employee_id == UUID(EMPLOYEE_ID))
            .where(CompOffBalance.is_active == True)
            .where(CompOffBalance.credits_available > 0)
        )
        balances = result.scalars().all()
        
        total_available = sum(b.credits_available for b in balances)
        
        print(f"   New available balance: {total_available}")
        
        if total_available > 0:
            print(f"   ✅ Success! Employee now has {total_available} credits available")
            return True
        else:
            print(f"   ❌ Still no credits available")
            return False

async def main():
    print("🚀 Restoring Comp-Off Balance for Testing")
    print("=" * 50)
    
    # Check current balance
    current_balance = await check_current_balance()
    
    if current_balance > 0:
        print(f"\n✅ Employee already has {current_balance} credits available!")
        return True
    
    # Create new credit
    success = await create_new_compoff_credit()
    if not success:
        print(f"\n❌ Failed to create new credit")
        return False
    
    # Verify new balance
    verified = await verify_new_balance()
    
    if verified:
        print(f"\n🎉 SUCCESS!")
        print(f"✅ Employee now has comp-off credits available")
        print(f"✅ Frontend should now allow comp-off applications")
        print(f"\n💡 You can now:")
        print(f"   1. Refresh the comp-off page")
        print(f"   2. Submit a new comp-off application")
        print(f"   3. Test the complete workflow again")
        return True
    else:
        print(f"\n❌ Failed to restore balance")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)