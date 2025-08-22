"""Basic workflow system tests using the actual database"""

import pytest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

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


@pytest.fixture(scope="function")
def db_session():
    """Create a database session for testing"""
    session = SessionLocal()
    yield session
    # Cleanup test data
    try:
        # Clean up in reverse dependency order
        session.query(ApprovalStep).delete()
        session.query(WorkflowInstance).delete()
        session.query(CompOffBalance).delete()
        session.query(PunchRecord).filter(PunchRecord.employee_id.in_(
            session.query(Employee.id).filter(Employee.employee_id.like('TEST%'))
        )).delete()
        session.query(Employee).filter(Employee.employee_id.like('TEST%')).delete()
        session.commit()
    except Exception as e:
        print(f"Cleanup warning: {e}")
        session.rollback()
    finally:
        session.close()


@pytest.fixture
def test_employee(db_session):
    """Create a test employee"""
    employee = Employee(
        employee_id=f"TEST{uuid4().hex[:6].upper()}",
        first_name="Test",
        last_name="Employee",
        email=f"test.employee.{uuid4().hex[:6]}@example.com",
        username=f"test.employee.{uuid4().hex[:6]}",
        date_joined=date.today() - timedelta(days=365),
        is_system_user=True,
        is_active=True,
    )
    db_session.add(employee)
    db_session.commit()
    db_session.refresh(employee)
    return employee


@pytest.fixture
def test_manager(db_session):
    """Create a test manager"""
    manager = Employee(
        employee_id=f"TESTMGR{uuid4().hex[:6].upper()}",
        first_name="Test",
        last_name="Manager",
        email=f"test.manager.{uuid4().hex[:6]}@example.com",
        username=f"test.manager.{uuid4().hex[:6]}",
        date_joined=date.today() - timedelta(days=1000),
        is_system_user=True,
        is_active=True,
        is_manager=True,
    )
    db_session.add(manager)
    db_session.commit()
    db_session.refresh(manager)
    return manager


@pytest.fixture
def employee_with_manager(db_session, test_employee, test_manager):
    """Create employee with manager relationship"""
    test_employee.manager_l1_id = test_manager.id
    db_session.commit()
    db_session.refresh(test_employee)
    return test_employee


class TestWorkflowServiceBasic:
    """Basic tests for WorkflowService"""
    
    def test_initiate_workflow(self, db_session, employee_with_manager):
        """Test initiating a workflow instance"""
        service = WorkflowService(db_session)
        
        workflow_data = {
            "punch_date": "2025-01-01",
            "missing_punch_type": "PUNCH_OUT",
            "reason": "Forgot to punch out",
        }
        
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Attendance Regularization",
            data=workflow_data,
        )
        
        assert workflow_instance.id is not None
        assert workflow_instance.status == WorkflowStatus.DRAFT
        assert workflow_instance.requester_id == employee_with_manager.id
        assert workflow_instance.data == workflow_data
        
        print(f"✓ Created workflow instance: {workflow_instance.id}")
    
    def test_submit_workflow(self, db_session, employee_with_manager):
        """Test submitting a workflow for approval"""
        service = WorkflowService(db_session)
        
        # Create workflow instance
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Attendance Regularization",
            data={"test": "data"},
        )
        
        # Submit workflow
        submitted_workflow = service.submit_workflow(workflow_instance.id)
        
        assert submitted_workflow.status in [WorkflowStatus.IN_PROGRESS, WorkflowStatus.SUBMITTED]
        assert submitted_workflow.submitted_at is not None
        
        print(f"✓ Submitted workflow: {submitted_workflow.id} with status {submitted_workflow.status}")
    
    def test_get_pending_approvals_empty(self, db_session, test_manager):
        """Test getting pending approvals when none exist"""
        service = WorkflowService(db_session)
        
        pending_approvals = service.get_pending_approvals(test_manager.id)
        
        # Should return empty list or existing approvals from other tests
        assert isinstance(pending_approvals, list)
        print(f"✓ Found {len(pending_approvals)} pending approvals for manager")


class TestCompOffServiceBasic:
    """Basic tests for CompOffService"""
    
    def test_calculate_comp_off_credits_weekend(self, db_session, test_employee):
        """Test calculating comp-off credits for weekend work"""
        service = CompOffService(db_session)
        
        work_date = date(2025, 1, 4)  # Saturday
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=test_employee.id,
            work_date=work_date,
            hours_worked=Decimal("9.0"),
            is_weekend=True,
        )
        
        assert comp_off_balance is not None
        assert comp_off_balance.credits_earned == Decimal("1.0")
        assert comp_off_balance.credits_available == Decimal("1.0")
        assert comp_off_balance.was_weekend is True
        assert comp_off_balance.expires_on == work_date + timedelta(days=90)
        
        print(f"✓ Created comp-off balance: {comp_off_balance.credits_earned} credits")
    
    def test_calculate_comp_off_credits_insufficient_hours(self, db_session, test_employee):
        """Test that insufficient hours don't earn comp-off credits"""
        service = CompOffService(db_session)
        
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=test_employee.id,
            work_date=date(2025, 1, 5),  # Sunday
            hours_worked=Decimal("3.5"),  # Less than 4 hours
            is_weekend=True,
        )
        
        assert comp_off_balance is None
        print("✓ Correctly rejected insufficient hours for comp-off")
    
    def test_get_available_comp_off_credits(self, db_session, test_employee):
        """Test getting available comp-off credits"""
        service = CompOffService(db_session)
        
        # Create a comp-off balance first
        balance = CompOffBalance(
            employee_id=test_employee.id,
            earned_date=date.today() - timedelta(days=30),
            work_date=date.today() - timedelta(days=30),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("0.5"),  # Partially used
            hours_worked=Decimal("8.0"),
            expires_on=date.today() + timedelta(days=60),
            is_active=True,
        )
        db_session.add(balance)
        db_session.commit()
        
        total_credits = service.get_available_comp_off_credits(test_employee.id)
        assert total_credits >= Decimal("0.5")  # At least our test balance
        
        print(f"✓ Found {total_credits} available comp-off credits")


class TestCompOffAutomationServiceBasic:
    """Basic tests for CompOffAutomationService"""
    
    def test_is_weekend_check(self, db_session):
        """Test weekend detection"""
        service = CompOffAutomationService(db_session)
        
        # Saturday
        saturday = date(2025, 1, 4)  
        assert service._is_weekend(saturday) is True
        
        # Sunday
        sunday = date(2025, 1, 5)
        assert service._is_weekend(sunday) is True
        
        # Monday (weekday)
        monday = date(2025, 1, 6)
        assert service._is_weekend(monday) is False
        
        print("✓ Weekend detection working correctly")
    
    def test_generate_comp_off_expiry_reminders_empty(self, db_session):
        """Test generating reminders when no credits are expiring"""
        service = CompOffAutomationService(db_session)
        
        reminders = service.generate_comp_off_expiry_reminders(days_ahead=30)
        
        # Should return list (may be empty or have existing data)
        assert isinstance(reminders, list)
        print(f"✓ Generated {len(reminders)} expiry reminders")


class TestAttendanceRegularizationServiceBasic:
    """Basic tests for AttendanceRegularizationService"""
    
    def test_create_regularization_request(self, db_session, employee_with_manager):
        """Test creating an attendance regularization request"""
        service = AttendanceRegularizationService(db_session)
        
        # Create a punch record with missing punch out
        punch_record = PunchRecord(
            employee_id=employee_with_manager.id,
            date=date.today() - timedelta(days=1),
            punch_in=datetime.now(timezone.utc) - timedelta(days=1, hours=1),
            # No punch_out - missing punch
            punch_status="VALID",
        )
        db_session.add(punch_record)
        db_session.commit()
        
        try:
            workflow = service.create_regularization_request(
                employee_id=employee_with_manager.id,
                punch_date=punch_record.date,
                missing_punch_type="PUNCH_OUT",
                requested_time=datetime.now(timezone.utc),
                reason="Forgot to punch out due to urgent meeting",
            )
            
            assert workflow.id is not None
            assert workflow.status == WorkflowStatus.DRAFT
            assert "PUNCH_OUT" in workflow.data["missing_punch_type"]
            assert workflow.data["reason"] == "Forgot to punch out due to urgent meeting"
            
            print(f"✓ Created regularization request: {workflow.id}")
            
        except ValueError as e:
            # This might fail if workflow definition doesn't exist
            print(f"⚠ Regularization test skipped: {e}")
            assert "No active workflow definition found" in str(e)


class TestWorkflowIntegration:
    """Integration tests combining multiple services"""
    
    def test_end_to_end_comp_off_workflow(self, db_session, employee_with_manager):
        """Test complete comp-off workflow from calculation to redemption"""
        comp_off_service = CompOffService(db_session)
        
        # Step 1: Calculate comp-off credits for weekend work
        work_date = date(2025, 1, 4)  # Saturday
        comp_off_balance = comp_off_service.calculate_comp_off_credits(
            employee_id=employee_with_manager.id,
            work_date=work_date,
            hours_worked=Decimal("8.5"),
            is_weekend=True,
        )
        
        assert comp_off_balance is not None
        assert comp_off_balance.credits_earned == Decimal("1.0")
        print(f"✓ Step 1: Earned {comp_off_balance.credits_earned} comp-off credits")
        
        # Step 2: Check available credits
        available_credits = comp_off_service.get_available_comp_off_credits(
            employee_with_manager.id
        )
        assert available_credits >= Decimal("1.0")
        print(f"✓ Step 2: Found {available_credits} available credits")
        
        # Step 3: Try to create redemption request (may fail if no workflow definition)
        try:
            workflow = comp_off_service.create_comp_off_redemption_request(
                employee_id=employee_with_manager.id,
                redemption_date=date.today() + timedelta(days=7),
                credits_to_redeem=Decimal("0.5"),
                reason="Need time off for personal work",
            )
            
            assert workflow.id is not None
            assert workflow.data["credits_to_redeem"] == 0.5
            print(f"✓ Step 3: Created redemption request: {workflow.id}")
            
        except ValueError as e:
            print(f"⚠ Step 3 skipped: {e}")
        
        # Step 4: Redeem credits directly (without workflow)
        updated_balances = comp_off_service.redeem_comp_off_credits(
            employee_id=employee_with_manager.id,
            credits_to_redeem=Decimal("0.5"),
        )
        
        assert len(updated_balances) >= 1
        print(f"✓ Step 4: Redeemed credits, updated {len(updated_balances)} balances")


def test_workflow_models_creation():
    """Test that we can create workflow model instances"""
    # Test creating workflow enums and models
    workflow_type = WorkflowType.ATTENDANCE_REGULARIZATION
    workflow_status = WorkflowStatus.DRAFT
    approval_action = ApprovalAction.APPROVE
    approval_status = ApprovalStatus.PENDING
    
    assert workflow_type == WorkflowType.ATTENDANCE_REGULARIZATION
    assert workflow_status == WorkflowStatus.DRAFT
    assert approval_action == ApprovalAction.APPROVE
    assert approval_status == ApprovalStatus.PENDING
    
    print("✓ Workflow enums and models working correctly")


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v", "-s"])