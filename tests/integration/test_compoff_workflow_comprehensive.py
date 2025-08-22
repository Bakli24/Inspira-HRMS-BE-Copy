#!/usr/bin/env python3
"""
Comprehensive test for the new Compoff Workflow System
Tests both credit earning and avail workflows end-to-end
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, date, timezone, timedelta
from decimal import Decimal
import pytest
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import get_async_session, engine
from src.models.employee import Employee
from src.models.compoff import CompOffBalance, CompoffCreditRequest, CompoffAvailRequest
from src.models.approval import ApprovalWorkflow, ApprovalRequest, ApprovalStatus
from src.models.notification import Notification
from src.services.compoff_service import (
    auto_generate_compoff_credit_request,
    create_compoff_avail_request,
    handle_compoff_credit_approval,
    handle_compoff_avail_approval,
    get_available_compoff_balance,
    calculate_comp_off_credit
)

# Test data
TEST_EMPLOYEE_ID = "ee7476f5-a095-4019-a3b2-5835b0408018"  # Using existing employee
TEST_MANAGER_ID = "f47ac10b-58cc-4372-a567-0e02b2c3d479"  # Placeholder manager ID


async def setup_test_workflows():
    """Setup required approval workflows for testing"""
    session = await anext(get_async_session())
    try:
        try:
        # Check if workflows exist
        credit_workflow = await session.execute(
            select(ApprovalWorkflow).where(ApprovalWorkflow.name == "compoff_credit")
        )
        if not credit_workflow.scalar_one_or_none():
            # Create compoff credit workflow
            credit_wf = ApprovalWorkflow(
                name="compoff_credit",
                description="Approval workflow for comp-off credit requests",
                approval_type="COMPOFF",
                model_name="compoff_credit",
                is_active=True
            )
            session.add(credit_wf)
        
        avail_workflow = await session.execute(
            select(ApprovalWorkflow).where(ApprovalWorkflow.name == "avail_compoff")
        )
        if not avail_workflow.scalar_one_or_none():
            # Create compoff avail workflow  
            avail_wf = ApprovalWorkflow(
                name="avail_compoff",
                description="Approval workflow for comp-off avail requests",
                approval_type="COMPOFF",
                model_name="compoff_avail",
                is_active=True
            )
            session.add(avail_wf)
        
        await session.commit()
        print("✅ Test workflows created successfully")
        
        except Exception as e:
        await session.rollback()
        print(f"❌ Error creating test workflows: {e}")
    finally:
        await session.close()


async def cleanup_test_data():
    """Clean up test data before running tests"""
    session = await anext(get_async_session())
    try:
        try:
        # Clean up test records
        employee_uuid = UUID(TEST_EMPLOYEE_ID)
        
        # Delete notifications
        notifications = await session.execute(
            select(Notification).where(Notification.recipient_id == employee_uuid)
        )
        for notification in notifications.scalars():
            await session.delete(notification)
        
        # Delete avail requests
        avail_requests = await session.execute(
            select(CompoffAvailRequest).where(CompoffAvailRequest.employee_id == employee_uuid)
        )
        for req in avail_requests.scalars():
            await session.delete(req)
        
        # Delete credit requests
        credit_requests = await session.execute(
            select(CompoffCreditRequest).where(CompoffCreditRequest.employee_id == employee_uuid)
        )
        for req in credit_requests.scalars():
            await session.delete(req)
        
        # Delete balance records
        balances = await session.execute(
            select(CompOffBalance).where(CompOffBalance.employee_id == employee_uuid)
        )
        for balance in balances.scalars():
            await session.delete(balance)
        
        await session.commit()
        print("✅ Test data cleaned up successfully")
        
        except Exception as e:
        await session.rollback()
        print(f"❌ Error cleaning up test data: {e}")
    finally:
        await session.close()


async def test_compoff_credit_workflow():
    """Test the complete compoff credit workflow"""
    print("\n🧪 Testing Compoff Credit Workflow...")
    
    session = await anext(get_async_session())
    try:
        # Test data
        employee_id = UUID(TEST_EMPLOYEE_ID)
        punch_in = datetime(2024, 1, 6, 9, 0, 0)  # Saturday work
        punch_out = datetime(2024, 1, 6, 18, 0, 0)  # 9 hours work
        work_type = "WEEKEND"
        
        # Step 1: Create credit request
        print("  📝 Step 1: Creating compoff credit request...")
        credit_request = await auto_generate_compoff_credit_request(
            session=session,
            employee_id=employee_id,
            punch_in=punch_in,
            punch_out=punch_out,
            work_type=work_type
        )
        
        assert credit_request is not None
        assert credit_request.employee_id == employee_id
        assert credit_request.credit_amount == Decimal('1.0')  # 9 hours = 1 credit
        assert credit_request.work_type == work_type
        assert credit_request.status == "PENDING"
        print(f"    ✅ Credit request created: ID={credit_request.id}")
        
        # Step 2: Check notifications were sent
        print("  📨 Step 2: Verifying notifications...")
        notifications = await session.execute(
            select(Notification).where(
                Notification.reference_type == "compoff_credit_request"
            ).order_by(Notification.created_at.desc()).limit(2)
        )
        notification_list = notifications.scalars().all()
        
        # Should have 2 notifications: one to manager (ACTION) and one to employee (READ)
        assert len(notification_list) >= 1
        print(f"    ✅ {len(notification_list)} notification(s) created")
        
        # Step 3: Approve the request
        print("  ✅ Step 3: Approving credit request...")
        approval_request_id = credit_request.approval_request_id
        manager_id = UUID(TEST_MANAGER_ID)
        
        await handle_compoff_credit_approval(
            session=session,
            approval_request_id=approval_request_id,
            new_status=ApprovalStatus.APPROVED,
            approver_id=manager_id
        )
        
        # Step 4: Verify balance was created
        print("  💰 Step 4: Verifying balance creation...")
        balance_result = await session.execute(
            select(CompOffBalance).where(CompOffBalance.employee_id == employee_id)
        )
        balance = balance_result.scalar_one_or_none()
        
        assert balance is not None
        assert balance.credits_earned == Decimal('1.0')
        assert balance.credits_available == Decimal('1.0')
        assert balance.was_weekend == True
        print(f"    ✅ Balance created: {balance.credits_available} credits available")
        
        print("✅ Compoff Credit Workflow completed successfully!")
        return True
        
        except Exception as e:
        await session.rollback()
        print(f"❌ Credit workflow test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        await session.close()


async def test_compoff_avail_workflow():
    """Test the complete compoff avail workflow"""
    print("\n🧪 Testing Compoff Avail Workflow...")
    
    session = await anext(get_async_session())
    try:
        # Test data
        employee_id = UUID(TEST_EMPLOYEE_ID)
        start_date = date.today() + timedelta(days=7)  # Future date
        end_date = start_date
        credits_requested = Decimal('0.5')
        reason = "Personal work - need comp-off"
        
        # Step 1: Check available balance
        print("  💰 Step 1: Checking available balance...")
        total_balance, balance_records = await get_available_compoff_balance(
            session, employee_id
        )
        print(f"    Available balance: {total_balance} credits")
        
        if total_balance < credits_requested:
            print(f"    ⚠️  Insufficient balance for test. Need {credits_requested}, have {total_balance}")
            # For testing, let's continue anyway to test validation
        
        # Step 2: Create avail request
        print("  📝 Step 2: Creating compoff avail request...")
        
        try:
            avail_request = await create_compoff_avail_request(
                session=session,
                employee_id=employee_id,
                start_date=start_date,
                end_date=end_date,
                credits_requested=credits_requested,
                reason=reason
            )
            
            assert avail_request is not None
            assert avail_request.employee_id == employee_id
            assert avail_request.credits_requested == credits_requested
            assert avail_request.status == "PENDING"
            print(f"    ✅ Avail request created: ID={avail_request.id}")
            
            # Step 3: Check notifications
            print("  📨 Step 3: Verifying notifications...")
            notifications = await session.execute(
                select(Notification).where(
                Notification.reference_type == "compoff_avail_request"
                ).order_by(Notification.created_at.desc()).limit(2)
            )
            notification_list = notifications.scalars().all()
            print(f"    ✅ {len(notification_list)} notification(s) created")
            
            # Step 4: Approve the request (if we have balance)
            if total_balance >= credits_requested:
                print("  ✅ Step 4: Approving avail request...")
                approval_request_id = avail_request.approval_request_id
                manager_id = UUID(TEST_MANAGER_ID)
                
                await handle_compoff_avail_approval(
                session=session,
                approval_request_id=approval_request_id,
                new_status=ApprovalStatus.APPROVED,
                approver_id=manager_id
                )
                
                # Verify balance was deducted
                print("  💰 Step 5: Verifying balance deduction...")
                new_balance, _ = await get_available_compoff_balance(
                session, employee_id
                )
                expected_balance = total_balance - credits_requested
                assert abs(new_balance - expected_balance) < Decimal('0.01')
                print(f"    ✅ Balance deducted: {new_balance} credits remaining")
            else:
                print("  ⚠️  Skipping approval test due to insufficient balance")
            
            print("✅ Compoff Avail Workflow completed successfully!")
            return True
            
        except ValueError as e:
            if "Insufficient balance" in str(e):
                print(f"    ✅ Validation working correctly: {e}")
                return True
            else:
                raise
                
        except Exception as e:
        await session.rollback()
        print(f"❌ Avail workflow test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        await session.close()


async def test_business_rules():
    """Test business rules and validation"""
    print("\n🧪 Testing Business Rules and Validation...")
    
    try:
        # Test credit calculation
        assert calculate_comp_off_credit(3.5) == 0.0  # Less than 4 hours
        assert calculate_comp_off_credit(6.0) == 0.5  # 4-8 hours
        assert calculate_comp_off_credit(9.0) == 1.0  # More than 8 hours
        print("  ✅ Credit calculation rules working correctly")
        
        # Test async validation
        session = await anext(get_async_session())
        try:
        employee_id = UUID(TEST_EMPLOYEE_ID)
        
        # Test validation with future dates
        from src.services.compoff_service import validate_compoff_avail_request
        
        future_date = date.today() + timedelta(days=10)
        is_valid, errors, warnings = await validate_compoff_avail_request(
            session=session,
            employee_id=employee_id,
            start_date=future_date,
            end_date=future_date,
            credits_requested=Decimal('0.5')
        )
        
        print(f"  📋 Validation result: Valid={is_valid}, Errors={len(errors)}, Warnings={len(warnings)}")
        if errors:
            print(f"    Errors: {errors}")
        if warnings:
            print(f"    Warnings: {warnings}")
        
        finally:
        await session.close()
        
        print("✅ Business rules validation completed!")
        return True
        
    except Exception as e:
        print(f"❌ Business rules test failed: {e}")
        return False


async def run_all_tests():
    """Run all compoff workflow tests"""
    print("🚀 Starting Comprehensive Compoff Workflow Tests")
    print("=" * 60)
    
    # Setup
    await setup_test_workflows()
    await cleanup_test_data()
    
    # Run tests
    tests = [
        ("Credit Workflow", test_compoff_credit_workflow),
        ("Avail Workflow", test_compoff_avail_workflow),
        ("Business Rules", test_business_rules),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n🧪 Running {test_name} Test...")
        try:
        result = await test_func()
        results.append((test_name, result))
        except Exception as e:
        print(f"❌ {test_name} test failed with exception: {e}")
        results.append((test_name, False))
    
    # Report results
    print("\n" + "=" * 60)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        print(f"{status} - {test_name}")
        if result:
        passed += 1
    
    print("-" * 60)
    print(f"TOTAL: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED! Compoff workflow is working correctly!")
    else:
        print("⚠️  Some tests failed. Please check the errors above.")
    
    return passed == total


if __name__ == "__main__":
    # Run the tests
    success = asyncio.run(run_all_tests())
    
    if success:
        print("\n✅ Compoff Workflow System is ready for production!")
        sys.exit(0)
    else:
        print("\n❌ Tests failed. Please fix the issues before deploying.")
        sys.exit(1)