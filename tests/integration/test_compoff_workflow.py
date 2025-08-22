#!/usr/bin/env python3
"""
Test script for comp-off approval workflow functionality
"""

import asyncio
import sys
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.approval import ApprovalRequest, ApprovalWorkflow, ApprovalStatus
from src.models.compoff import CompOff
from src.services.compoff_service import auto_generate_compoff, request_avail_compoff, handle_approval_status_change

async def test_compoff_workflow():
    """Test the complete comp-off workflow"""
    # Use the same session factory as the main app
    from src.db.database import AsyncSessionLocal
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Comp-Off Approval Workflow")
            print("=" * 50)
            
            # 1. Get a test employee
            employee_result = await session.execute(
                select(Employee).where(Employee.is_active == True).limit(1)
            )
            employee = employee_result.scalar_one_or_none()
            
            if not employee:
                print("❌ No active employees found in database")
                return
                
            print(f"👤 Test Employee: {employee.full_name} ({employee.employee_id})")
            
            # 2. Check if comp-off credit workflow exists
            workflow_result = await session.execute(
                select(ApprovalWorkflow).where(ApprovalWorkflow.name == "compoff_credit")
            )
            workflow = workflow_result.scalar_one_or_none()
            
            if not workflow:
                print("❌ Comp-off credit workflow not found")
                return
                
            print(f"🔧 Workflow found: {workflow.name} ({workflow.approval_type})")
            
            # 3. Test credit calculation
            from src.services.compoff_service import calculate_comp_off_credit
            print(f"💡 Credit calculations:")
            print(f"   4 hours = {calculate_comp_off_credit(4)} credits")
            print(f"   6 hours = {calculate_comp_off_credit(6)} credits") 
            print(f"   8 hours = {calculate_comp_off_credit(8)} credits")
            print(f"   10 hours = {calculate_comp_off_credit(10)} credits")
            
            # 4. Test auto-generation (simulate weekend work)
            test_date = datetime.now() - timedelta(days=1)  # Yesterday
            punch_in = test_date.replace(hour=9, minute=0, second=0, microsecond=0)
            punch_out = test_date.replace(hour=18, minute=0, second=0, microsecond=0)  # 9 hours
            
            print(f"\n🎯 Simulating weekend work:")
            print(f"   Date: {punch_in.strftime('%Y-%m-%d %A')}")
            print(f"   Hours: {punch_in.strftime('%H:%M')} - {punch_out.strftime('%H:%M')} (9 hours)")
            
            # Note: auto_generate_compoff only works for weekends, so this might not trigger
            # unless the test date is a weekend
            if punch_in.weekday() in [5, 6]:  # Saturday or Sunday
                try:
                    result = await auto_generate_compoff(session, employee.id, punch_in, punch_out)
                    if result:
                        print("✅ Auto comp-off generation successful")
                    else:
                        print("ℹ️  No comp-off generated (insufficient hours)")
                except Exception as e:
                    print(f"⚠️  Auto generation test: {e}")
            else:
                print("ℹ️  Skipping auto-generation (not a weekend)")
            
            # 5. Check pending approval requests
            pending_result = await session.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.status == ApprovalStatus.PENDING,
                    ApprovalRequest.entity_type == "compoff"
                )
                .limit(5)
            )
            pending_requests = pending_result.scalars().all()
            
            print(f"\n📋 Pending comp-off approval requests: {len(pending_requests)}")
            
            # 6. Check existing comp-off balances
            compoff_result = await session.execute(
                select(CompOff).where(CompOff.employee_id == employee.id)
            )
            compoff_balances = compoff_result.scalars().all()
            
            total_credits = sum(c.credit for c in compoff_balances)
            print(f"💰 Current comp-off balance for {employee.full_name}: {total_credits} credits")
            
            if compoff_balances:
                print("   Breakdown:")
                for compoff in compoff_balances:
                    print(f"     {compoff.date}: {compoff.credit} credits ({compoff.reason})")
            
            # 7. Test redemption request (if employee has credits)
            if total_credits > 0:
                print(f"\n🏖️  Testing comp-off redemption request...")
                
                start_date = date.today() + timedelta(days=7)  # Next week
                end_date = start_date
                reason = "Personal work - testing comp-off system"
                
                try:
                    redemption_request = await request_avail_compoff(
                        session, employee.id, start_date, end_date, reason
                    )
                    print(f"✅ Redemption request created: ID {redemption_request.id}")
                    print(f"   Date: {start_date}")
                    print(f"   Reason: {reason}")
                except Exception as e:
                    print(f"⚠️  Redemption request test: {e}")
            
            print(f"\n🎉 Comp-off workflow test completed successfully!")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_compoff_workflow())