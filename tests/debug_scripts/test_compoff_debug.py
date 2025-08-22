#!/usr/bin/env python3
"""
Debug the compoff notification issue
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, date
from uuid import UUID

from src.db.database import get_async_session
from src.services.compoff_service import auto_generate_compoff_credit_request

async def test_compoff_creation():
    """Test creating a compoff credit request"""
    print("🧪 Testing compoff credit request creation for IEIPL2708...")
    
    # Employee ID for IEIPL2708
    employee_id = UUID("ee7476f5-a095-4019-a3b2-5835b0408018")
    
    # Test data (weekend work)
    punch_in = datetime(2025, 8, 9, 9, 0, 0)  # Saturday work
    punch_out = datetime(2025, 8, 9, 18, 0, 0)  # 9 hours work
    work_type = "WEEKEND"
    
    session_gen = get_async_session()
    session = await anext(session_gen)
    
    try:
        print(f"  Employee ID: {employee_id}")
        print(f"  Punch in: {punch_in}")
        print(f"  Punch out: {punch_out}")
        print(f"  Work type: {work_type}")
        
        # Try to create credit request
        result = await auto_generate_compoff_credit_request(
            session=session,
            employee_id=employee_id,
            punch_in=punch_in,
            punch_out=punch_out,
            work_type=work_type
        )
        
        if result:
            print(f"✅ SUCCESS: Credit request created!")
            print(f"   ID: {result.id}")
            print(f"   Credit amount: {result.credit_amount}")
            print(f"   Status: {result.status}")
            print(f"   Approval request ID: {result.approval_request_id}")
        else:
            print("❌ FAILED: No result returned")
            
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        await session.close()

async def check_existing_requests():
    """Check if there are existing requests for this employee"""
    print("🔍 Checking existing requests...")
    
    session_gen = get_async_session()
    session = await anext(session_gen)
    
    try:
        from sqlalchemy import select
        from src.models.compoff import CompoffCreditRequest
        
        employee_id = UUID("ee7476f5-a095-4019-a3b2-5835b0408018")
        
        result = await session.execute(
            select(CompoffCreditRequest).where(
                CompoffCreditRequest.employee_id == employee_id
            ).order_by(CompoffCreditRequest.created_at.desc()).limit(5)
        )
        
        requests = result.scalars().all()
        
        print(f"  Found {len(requests)} existing credit requests:")
        for req in requests:
            print(f"    - {req.work_date}: {req.credit_amount} credits, Status: {req.status}")
            
    except Exception as e:
        print(f"❌ ERROR checking existing requests: {e}")
        
    finally:
        await session.close()

if __name__ == "__main__":
    asyncio.run(check_existing_requests())
    print()
    asyncio.run(test_compoff_creation())