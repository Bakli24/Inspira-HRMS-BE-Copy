"""Manual workflow system tests without pytest dependencies"""

import sys
import traceback
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

# Add project root to path
sys.path.append('.')

from src.db.database import SessionLocal
from src.models.employee import Employee
from src.models.punch import PunchRecord
from src.models.workflow import (
    WorkflowDefinition,
    WorkflowInstance,
    ApprovalStep,
    CompOffBalance,
    WorkflowType,
    WorkflowStatus,
    ApprovalStatus,
    ApprovalAction,
)
from src.services.workflow_service import (
    WorkflowService,
    AttendanceRegularizationService,
    CompOffService,
)
from src.services.comp_off_automation import CompOffAutomationService


def create_test_employee(session, emp_id_suffix="001"):
    """Create a test employee"""
    employee = Employee(
        employee_id=f"TEST{emp_id_suffix}",
        first_name="Test",
        last_name="Employee",
        email=f"test{emp_id_suffix}@example.com",
        username=f"test{emp_id_suffix}",
        date_joined=date.today() - timedelta(days=365),
        is_system_user=True,
        is_active=True,
    )
    session.add(employee)
    session.commit()
    session.refresh(employee)
    return employee


def create_test_manager(session, mgr_id_suffix="001"):
    """Create a test manager"""
    manager = Employee(
        employee_id=f"TESTMGR{mgr_id_suffix}",
        first_name="Test",
        last_name="Manager",
        email=f"manager{mgr_id_suffix}@example.com",
        username=f"manager{mgr_id_suffix}",
        date_joined=date.today() - timedelta(days=1000),
        is_system_user=True,
        is_active=True,
        is_manager=True,
    )
    session.add(manager)
    session.commit()
    session.refresh(manager)
    return manager


def cleanup_test_data(session):
    """Clean up test data"""
    try:
        # Clean up in reverse dependency order
        session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id.in_(
                session.query(WorkflowInstance.id).filter(
                    WorkflowInstance.requester_id.in_(
                        session.query(Employee.id).filter(Employee.employee_id.like('TEST%'))
                    )
                )
            )
        ).delete()
        
        session.query(WorkflowInstance).filter(
            WorkflowInstance.requester_id.in_(
                session.query(Employee.id).filter(Employee.employee_id.like('TEST%'))
            )
        ).delete()
        
        session.query(CompOffBalance).filter(
            CompOffBalance.employee_id.in_(
                session.query(Employee.id).filter(Employee.employee_id.like('TEST%'))
            )
        ).delete()
        
        session.query(PunchRecord).filter(
            PunchRecord.employee_id.in_(
                session.query(Employee.id).filter(Employee.employee_id.like('TEST%'))
            )
        ).delete()
        
        session.query(Employee).filter(Employee.employee_id.like('TEST%')).delete()
        session.commit()
        print("SUCCESS: Test data cleaned up")
    except Exception as e:
        print(f"WARNING: Cleanup warning: {e}")
        session.rollback()


def test_basic_workflow_creation():
    """Test basic workflow creation"""
    session = SessionLocal()
    try:
        print("\n=== Testing Basic Workflow Creation ===")
        
        # Create test employee and manager
        employee = create_test_employee(session, f"{uuid4().hex[:6]}")
        manager = create_test_manager(session, f"{uuid4().hex[:6]}")
        
        # Set manager relationship
        employee.manager_l1_id = manager.id
        session.commit()
        
        # Create workflow service
        service = WorkflowService(session)
        
        # Create workflow instance
        workflow_data = {
            "punch_date": "2025-01-01",
            "missing_punch_type": "PUNCH_OUT",
            "reason": "Forgot to punch out during testing",
        }
        
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee.id,
            title="Test Attendance Regularization",
            data=workflow_data,
        )
        
        assert workflow_instance.id is not None, "Workflow instance should have an ID"
        assert workflow_instance.status == WorkflowStatus.DRAFT, "Initial status should be DRAFT"
        assert workflow_instance.requester_id == employee.id, "Requester should match"
        assert workflow_instance.data == workflow_data, "Data should match"
        
        print(f"SUCCESS: Created workflow instance: {workflow_instance.id}")
        print(f"SUCCESS: Status: {workflow_instance.status}")
        print(f"SUCCESS: Requester: {employee.employee_id}")
        
        return True
        
    except Exception as e:
        print(f"FAILED: Test failed: {e}")
        traceback.print_exc()
        return False
    finally:
        cleanup_test_data(session)
        session.close()


def test_workflow_submission():
    """Test workflow submission and approval process"""
    session = SessionLocal()
    try:
        print("\n=== Testing Workflow Submission ===")
        
        # Create test employee and manager
        employee = create_test_employee(session, f"{uuid4().hex[:6]}")
        manager = create_test_manager(session, f"{uuid4().hex[:6]}")
        
        # Set manager relationship
        employee.manager_l1_id = manager.id
        session.commit()
        
        # Create workflow service
        service = WorkflowService(session)
        
        # Create and submit workflow
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee.id,
            title="Test Workflow Submission",
            data={"test": "data"},
        )
        
        submitted_workflow = service.submit_workflow(workflow_instance.id)
        
        assert submitted_workflow.status in [WorkflowStatus.IN_PROGRESS, WorkflowStatus.SUBMITTED], \
            f"Status should be IN_PROGRESS or SUBMITTED, got {submitted_workflow.status}"
        assert submitted_workflow.submitted_at is not None, "Should have submission timestamp"
        
        print(f"SUCCESS: Submitted workflow: {submitted_workflow.id}")
        print(f"SUCCESS: Status: {submitted_workflow.status}")
        print(f"SUCCESS: Submitted at: {submitted_workflow.submitted_at}")
        
        # Check approval steps
        approval_steps = session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id == workflow_instance.id
        ).all()
        
        print(f"SUCCESS: Created {len(approval_steps)} approval steps")
        for step in approval_steps:
            print(f"  - Level {step.step_level}: {step.step_name} -> {step.assigned_to_id}")
        
        return True
        
    except Exception as e:
        print(f"FAILED: Test failed: {e}")
        traceback.print_exc()
        return False
    finally:
        cleanup_test_data(session)
        session.close()


def test_comp_off_calculations():
    """Test comp-off credit calculations"""
    session = SessionLocal()
    try:
        print("\n=== Testing Comp-Off Calculations ===")
        
        # Create test employee
        employee = create_test_employee(session, f"{uuid4().hex[:6]}")
        
        # Create comp-off service
        service = CompOffService(session)
        
        # Test weekend work - full day
        work_date = date(2025, 1, 4)  # Saturday
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=employee.id,
            work_date=work_date,
            hours_worked=Decimal("9.0"),
            is_weekend=True,
        )
        
        assert comp_off_balance is not None, "Should create comp-off balance"
        assert comp_off_balance.credits_earned == Decimal("1.0"), "Should earn 1.0 credit for 9 hours"
        assert comp_off_balance.credits_available == Decimal("1.0"), "All credits should be available"
        assert comp_off_balance.was_weekend is True, "Should mark as weekend work"
        assert comp_off_balance.expires_on == date.today() + timedelta(days=90), "Should expire in 90 days from earned date"
        
        print(f"SUCCESS: Weekend work: {comp_off_balance.credits_earned} credits earned")
        print(f"SUCCESS: Available: {comp_off_balance.credits_available} credits")
        print(f"SUCCESS: Expires on: {comp_off_balance.expires_on}")
        
        # Test insufficient hours
        insufficient_balance = service.calculate_comp_off_credits(
            employee_id=employee.id,
            work_date=date(2025, 1, 5),  # Sunday
            hours_worked=Decimal("3.5"),  # Less than 4 hours
            is_weekend=True,
        )
        
        assert insufficient_balance is None, "Should not create balance for insufficient hours"
        print("SUCCESS: Correctly rejected insufficient hours")
        
        # Test getting available credits
        total_credits = service.get_available_comp_off_credits(employee.id)
        assert total_credits >= Decimal("1.0"), "Should have at least 1.0 credit"
        print(f"SUCCESS: Total available credits: {total_credits}")
        
        return True
        
    except Exception as e:
        print(f"FAILED: Test failed: {e}")
        traceback.print_exc()
        return False
    finally:
        cleanup_test_data(session)
        session.close()


def test_comp_off_redemption():
    """Test comp-off credit redemption"""
    session = SessionLocal()
    try:
        print("\n=== Testing Comp-Off Redemption ===")
        
        # Create test data
        employee = create_test_employee(session, f"{uuid4().hex[:6]}")
        service = CompOffService(session)
        
        # Create comp-off balances with different dates (for FIFO testing)
        old_balance = CompOffBalance(
            employee_id=employee.id,
            earned_date=date.today() - timedelta(days=60),
            work_date=date.today() - timedelta(days=60),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("1.0"),
            hours_worked=Decimal("8.0"),
            expires_on=date.today() + timedelta(days=30),
            is_active=True,
        )
        
        new_balance = CompOffBalance(
            employee_id=employee.id,
            earned_date=date.today() - timedelta(days=30),
            work_date=date.today() - timedelta(days=30),
            credits_earned=Decimal("0.5"),
            credits_available=Decimal("0.5"),
            hours_worked=Decimal("6.0"),
            expires_on=date.today() + timedelta(days=60),
            is_active=True,
        )
        
        session.add(old_balance)
        session.add(new_balance)
        session.commit()
        
        # Test FIFO redemption
        updated_balances = service.redeem_comp_off_credits(
            employee_id=employee.id,
            credits_to_redeem=Decimal("1.0"),
        )
        
        assert len(updated_balances) == 1, "Should update one balance"
        assert updated_balances[0].id == old_balance.id, "Should use oldest balance first (FIFO)"
        assert updated_balances[0].credits_available == Decimal("0.0"), "Old balance should be fully used"
        
        # Check that newer balance is untouched
        session.refresh(new_balance)
        assert new_balance.credits_available == Decimal("0.5"), "New balance should be untouched"
        
        print("SUCCESS: FIFO redemption working correctly")
        print(f"SUCCESS: Redeemed from oldest balance: {updated_balances[0].earned_date}")
        
        return True
        
    except Exception as e:
        print(f"FAILED: Test failed: {e}")
        traceback.print_exc()
        return False
    finally:
        cleanup_test_data(session)
        session.close()


def test_comp_off_automation():
    """Test comp-off automation service"""
    session = SessionLocal()
    try:
        print("\n=== Testing Comp-Off Automation ===")
        
        # Create test employee
        employee = create_test_employee(session, f"{uuid4().hex[:6]}")
        service = CompOffAutomationService(session)
        
        # Test weekend detection
        saturday = date(2025, 1, 4)  # Saturday
        sunday = date(2025, 1, 5)    # Sunday
        monday = date(2025, 1, 6)    # Monday
        
        assert service._is_weekend(saturday) is True, "Should detect Saturday as weekend"
        assert service._is_weekend(sunday) is True, "Should detect Sunday as weekend"
        assert service._is_weekend(monday) is False, "Should detect Monday as weekday"
        
        print("SUCCESS: Weekend detection working correctly")
        
        # Test daily processing for weekend
        punch_record = PunchRecord(
            employee_id=employee.id,
            date=saturday,
            punch_in=datetime.combine(saturday, datetime.min.time().replace(tzinfo=timezone.utc)) + timedelta(hours=9),
            punch_out=datetime.combine(saturday, datetime.min.time().replace(tzinfo=timezone.utc)) + timedelta(hours=18),
            total_hours=Decimal("9.0"),
            punch_status="VALID",
        )
        session.add(punch_record)
        session.commit()
        
        result = service.process_daily_comp_off_calculations(saturday)
        
        assert result["processed_date"] == saturday.isoformat(), "Should process correct date"
        assert result["total_punch_records"] == 1, "Should find one punch record"
        assert result["comp_off_eligible_records"] == 1, "Should be eligible for comp-off"
        assert result["comp_off_credits_created"] == 1, "Should create one comp-off balance"
        assert result["total_credits_earned"] == Decimal("1.0"), "Should earn 1.0 credit"
        
        print(f"SUCCESS: Daily processing: {result['total_credits_earned']} credits created")
        
        # Test expiry handling
        expired_balance = CompOffBalance(
            employee_id=employee.id,
            earned_date=date.today() - timedelta(days=100),
            work_date=date.today() - timedelta(days=100),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("0.5"),
            hours_worked=Decimal("8.0"),
            expires_on=date.today() - timedelta(days=10),  # Already expired
            is_expired=False,
            is_active=True,
        )
        session.add(expired_balance)
        session.commit()
        
        expiry_result = service.expire_old_comp_off_credits()
        
        assert expiry_result["expired_count"] == 1, "Should expire one balance"
        assert expiry_result["total_credits_expired"] == Decimal("0.5"), "Should expire available credits"
        
        print(f"SUCCESS: Expiry processing: {expiry_result['expired_count']} balances expired")
        
        return True
        
    except Exception as e:
        print(f"FAILED: Test failed: {e}")
        traceback.print_exc()
        return False
    finally:
        cleanup_test_data(session)
        session.close()


def run_all_tests():
    """Run all manual tests"""
    print("Starting Workflow System Manual Tests")
    print("=" * 50)
    
    tests = [
        ("Basic Workflow Creation", test_basic_workflow_creation),
        ("Workflow Submission", test_workflow_submission),
        ("Comp-Off Calculations", test_comp_off_calculations),
        ("Comp-Off Redemption", test_comp_off_redemption),
        ("Comp-Off Automation", test_comp_off_automation),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        print(f"\nRunning: {test_name}")
        if test_func():
            passed += 1
            print(f"SUCCESS: {test_name} PASSED")
        else:
            failed += 1
            print(f"FAILED: {test_name} FAILED")
    
    print("\n" + "=" * 50)
    print(f"TEST SUMMARY: {passed} passed, {failed} failed")
    
    if failed == 0:
        print("SUCCESS: All tests passed!")
        return True
    else:
        print("FAILED: Some tests failed!")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)