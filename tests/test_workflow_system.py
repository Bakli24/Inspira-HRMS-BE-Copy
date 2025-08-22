"""Comprehensive test cases for the workflow system"""

import pytest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.main import app
from src.db.database import Base, get_db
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


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_workflow.db"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database session for each test"""
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def sample_employee(db_session):
    """Create a sample employee for testing"""
    employee = Employee(
        employee_id="TEST001",
        first_name="John",
        last_name="Doe",
        email="john.doe@example.com",
        username="john.doe",
        date_joined=date.today() - timedelta(days=365),
        is_system_user=True,
        is_active=True,
    )
    db_session.add(employee)
    db_session.commit()
    db_session.refresh(employee)
    return employee


@pytest.fixture
def sample_manager(db_session):
    """Create a sample manager for testing"""
    manager = Employee(
        employee_id="MGR001",
        first_name="Jane",
        last_name="Manager",
        email="jane.manager@example.com",
        username="jane.manager",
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
def sample_admin(db_session):
    """Create a sample admin for testing"""
    admin = Employee(
        employee_id="ADMIN001",
        first_name="Admin",
        last_name="User",
        email="admin@example.com",
        username="admin",
        date_joined=date.today() - timedelta(days=2000),
        is_system_user=True,
        is_active=True,
        is_admin=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture
def employee_with_manager(db_session, sample_employee, sample_manager):
    """Create employee with manager relationship"""
    sample_employee.manager_l1_id = sample_manager.id
    db_session.commit()
    db_session.refresh(sample_employee)
    return sample_employee


@pytest.fixture
def sample_workflow_definition(db_session, sample_admin):
    """Create a sample workflow definition"""
    workflow_def = WorkflowDefinition(
        workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
        name="Test Attendance Regularization",
        description="Test workflow for attendance regularization",
        approval_chain={
            "chain": [
                {
                    "level": 1,
                    "name": "Manager Approval",
                    "approver_type": "MANAGER",
                    "required": True,
                    "can_delegate": True,
                    "due_days": 3,
                }
            ]
        },
        business_rules={
            "max_days_retroactive": 30,
            "require_reason": True,
        },
        is_active=True,
        created_by_id=sample_admin.id,
    )
    db_session.add(workflow_def)
    db_session.commit()
    db_session.refresh(workflow_def)
    return workflow_def


@pytest.fixture
def sample_punch_record(db_session, sample_employee):
    """Create a sample punch record with missing punch out"""
    punch_record = PunchRecord(
        employee_id=sample_employee.id,
        date=date.today() - timedelta(days=1),
        punch_in=datetime.now(timezone.utc) - timedelta(days=1, hours=1),
        # No punch_out - missing punch
        punch_status="VALID",
        total_hours=None,  # Can't calculate without punch_out
    )
    db_session.add(punch_record)
    db_session.commit()
    db_session.refresh(punch_record)
    return punch_record


class TestWorkflowService:
    """Test cases for WorkflowService"""
    
    def test_create_workflow_definition(self, db_session, sample_admin):
        """Test creating a workflow definition"""
        service = WorkflowService(db_session)
        
        workflow_def = service.create_workflow_definition(
            workflow_type=WorkflowType.COMP_OFF_REDEMPTION,
            name="Test Comp-Off Redemption",
            approval_chain=[
                {
                    "level": 1,
                    "approver_type": "MANAGER",
                    "required": True,
                }
            ],
            created_by_id=sample_admin.id,
            description="Test workflow for comp-off redemption",
        )
        
        assert workflow_def.id is not None
        assert workflow_def.workflow_type == WorkflowType.COMP_OFF_REDEMPTION
        assert workflow_def.name == "Test Comp-Off Redemption"
        assert workflow_def.is_active is True
    
    def test_initiate_workflow(self, db_session, sample_workflow_definition, employee_with_manager):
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
    
    def test_submit_workflow(self, db_session, sample_workflow_definition, employee_with_manager):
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
        
        assert submitted_workflow.status == WorkflowStatus.IN_PROGRESS
        assert submitted_workflow.submitted_at is not None
        assert submitted_workflow.current_level == 1
        
        # Check that approval steps were created
        approval_steps = db_session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id == workflow_instance.id
        ).all()
        
        assert len(approval_steps) >= 1
        assert approval_steps[0].assigned_to_id == employee_with_manager.manager_l1_id
        assert approval_steps[0].status == ApprovalStatus.PENDING
    
    def test_process_approval_approve(self, db_session, sample_workflow_definition, employee_with_manager, sample_manager):
        """Test approving a workflow step"""
        service = WorkflowService(db_session)
        
        # Create and submit workflow
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Attendance Regularization",
            data={"test": "data"},
        )
        service.submit_workflow(workflow_instance.id)
        
        # Get the approval step
        approval_step = db_session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id == workflow_instance.id
        ).first()
        
        # Process approval
        updated_step = service.process_approval(
            approval_step_id=approval_step.id,
            action=ApprovalAction.APPROVE,
            approver_id=sample_manager.id,
            comments="Approved - looks good",
        )
        
        assert updated_step.status == ApprovalStatus.APPROVED
        assert updated_step.action == ApprovalAction.APPROVE
        assert updated_step.comments == "Approved - looks good"
        assert updated_step.responded_at is not None
        
        # Check workflow status
        db_session.refresh(workflow_instance)
        assert workflow_instance.status == WorkflowStatus.APPROVED
        assert workflow_instance.completed_at is not None
    
    def test_process_approval_reject(self, db_session, sample_workflow_definition, employee_with_manager, sample_manager):
        """Test rejecting a workflow step"""
        service = WorkflowService(db_session)
        
        # Create and submit workflow
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Attendance Regularization",
            data={"test": "data"},
        )
        service.submit_workflow(workflow_instance.id)
        
        # Get the approval step
        approval_step = db_session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id == workflow_instance.id
        ).first()
        
        # Process rejection
        updated_step = service.process_approval(
            approval_step_id=approval_step.id,
            action=ApprovalAction.REJECT,
            approver_id=sample_manager.id,
            comments="Insufficient information provided",
        )
        
        assert updated_step.status == ApprovalStatus.REJECTED
        assert updated_step.action == ApprovalAction.REJECT
        assert updated_step.comments == "Insufficient information provided"
        
        # Check workflow status
        db_session.refresh(workflow_instance)
        assert workflow_instance.status == WorkflowStatus.REJECTED
        assert workflow_instance.completed_at is not None
    
    def test_get_pending_approvals(self, db_session, sample_workflow_definition, employee_with_manager, sample_manager):
        """Test getting pending approvals for a manager"""
        service = WorkflowService(db_session)
        
        # Create and submit workflow
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Attendance Regularization",
            data={"test": "data"},
        )
        service.submit_workflow(workflow_instance.id)
        
        # Get pending approvals
        pending_approvals = service.get_pending_approvals(sample_manager.id)
        
        assert len(pending_approvals) == 1
        assert pending_approvals[0].assigned_to_id == sample_manager.id
        assert pending_approvals[0].status == ApprovalStatus.PENDING


class TestAttendanceRegularizationService:
    """Test cases for AttendanceRegularizationService"""
    
    def test_create_regularization_request(self, db_session, employee_with_manager, sample_punch_record):
        """Test creating an attendance regularization request"""
        service = AttendanceRegularizationService(db_session)
        
        # Create workflow definition for testing
        workflow_def = WorkflowDefinition(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            name="Test Attendance Regularization",
            approval_chain={"chain": [{"level": 1, "approver_type": "MANAGER", "required": True}]},
            is_active=True,
            created_by_id=employee_with_manager.id,
        )
        db_session.add(workflow_def)
        db_session.commit()
        
        workflow = service.create_regularization_request(
            employee_id=employee_with_manager.id,
            punch_date=sample_punch_record.date,
            missing_punch_type="PUNCH_OUT",
            requested_time=datetime.now(timezone.utc),
            reason="Forgot to punch out due to urgent meeting",
        )
        
        assert workflow.id is not None
        assert workflow.status == WorkflowStatus.DRAFT
        assert "PUNCH_OUT" in workflow.data["missing_punch_type"]
        assert workflow.data["reason"] == "Forgot to punch out due to urgent meeting"
    
    def test_create_regularization_invalid_punch_type(self, db_session, employee_with_manager):
        """Test creating regularization for already existing punch"""
        service = AttendanceRegularizationService(db_session)
        
        # Create punch record with both punch in and out
        complete_punch = PunchRecord(
            employee_id=employee_with_manager.id,
            date=date.today(),
            punch_in=datetime.now(timezone.utc) - timedelta(hours=8),
            punch_out=datetime.now(timezone.utc),
            punch_status="VALID",
        )
        db_session.add(complete_punch)
        db_session.commit()
        
        with pytest.raises(ValueError, match="Punch in already recorded"):
            service.create_regularization_request(
                employee_id=employee_with_manager.id,
                punch_date=complete_punch.date,
                missing_punch_type="PUNCH_IN",
                reason="Test",
            )


class TestCompOffService:
    """Test cases for CompOffService"""
    
    def test_calculate_comp_off_credits_weekend_full_day(self, db_session, sample_employee):
        """Test calculating comp-off credits for full day weekend work"""
        service = CompOffService(db_session)
        
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=date(2025, 1, 4),  # Saturday
            hours_worked=Decimal("9.0"),
            is_weekend=True,
        )
        
        assert comp_off_balance is not None
        assert comp_off_balance.credits_earned == Decimal("1.0")
        assert comp_off_balance.credits_available == Decimal("1.0")
        assert comp_off_balance.was_weekend is True
        assert comp_off_balance.expires_on == date(2025, 1, 4) + timedelta(days=90)
    
    def test_calculate_comp_off_credits_weekend_half_day(self, db_session, sample_employee):
        """Test calculating comp-off credits for half day weekend work"""
        service = CompOffService(db_session)
        
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=date(2025, 1, 5),  # Sunday
            hours_worked=Decimal("6.0"),
            is_weekend=True,
        )
        
        assert comp_off_balance is not None
        assert comp_off_balance.credits_earned == Decimal("0.5")
        assert comp_off_balance.credits_available == Decimal("0.5")
    
    def test_calculate_comp_off_credits_holiday(self, db_session, sample_employee):
        """Test calculating comp-off credits for holiday work"""
        service = CompOffService(db_session)
        
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=date(2025, 1, 1),  # New Year's Day
            hours_worked=Decimal("8.5"),
            is_holiday=True,
        )
        
        assert comp_off_balance is not None
        assert comp_off_balance.credits_earned == Decimal("1.0")
        assert comp_off_balance.was_holiday is True
    
    def test_calculate_comp_off_credits_insufficient_hours(self, db_session, sample_employee):
        """Test that insufficient hours don't earn comp-off credits"""
        service = CompOffService(db_session)
        
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=date(2025, 1, 4),  # Saturday
            hours_worked=Decimal("3.5"),  # Less than 4 hours
            is_weekend=True,
        )
        
        assert comp_off_balance is None
    
    def test_calculate_comp_off_credits_regular_day(self, db_session, sample_employee):
        """Test that regular weekday work doesn't earn comp-off credits"""
        service = CompOffService(db_session)
        
        comp_off_balance = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=date(2025, 1, 2),  # Thursday
            hours_worked=Decimal("8.0"),
            is_weekend=False,
            is_holiday=False,
        )
        
        assert comp_off_balance is None
    
    def test_get_available_comp_off_credits(self, db_session, sample_employee):
        """Test getting available comp-off credits"""
        service = CompOffService(db_session)
        
        # Create some comp-off balances
        balance1 = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=30),
            work_date=date.today() - timedelta(days=30),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("0.5"),  # Partially used
            hours_worked=Decimal("8.0"),
            expires_on=date.today() + timedelta(days=60),
            is_active=True,
        )
        
        balance2 = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=15),
            work_date=date.today() - timedelta(days=15),
            credits_earned=Decimal("0.5"),
            credits_available=Decimal("0.5"),  # Fully available
            hours_worked=Decimal("6.0"),
            expires_on=date.today() + timedelta(days=75),
            is_active=True,
        )
        
        db_session.add(balance1)
        db_session.add(balance2)
        db_session.commit()
        
        total_credits = service.get_available_comp_off_credits(sample_employee.id)
        assert total_credits == Decimal("1.0")  # 0.5 + 0.5
    
    def test_redeem_comp_off_credits_fifo(self, db_session, sample_employee):
        """Test redeeming comp-off credits using FIFO logic"""
        service = CompOffService(db_session)
        
        # Create balances with different dates (oldest first)
        old_balance = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=60),
            work_date=date.today() - timedelta(days=60),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("1.0"),
            hours_worked=Decimal("8.0"),
            expires_on=date.today() + timedelta(days=30),
            is_active=True,
        )
        
        new_balance = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=30),
            work_date=date.today() - timedelta(days=30),
            credits_earned=Decimal("0.5"),
            credits_available=Decimal("0.5"),
            hours_worked=Decimal("6.0"),
            expires_on=date.today() + timedelta(days=60),
            is_active=True,
        )
        
        db_session.add(old_balance)
        db_session.add(new_balance)
        db_session.commit()
        
        # Redeem 1.0 credits
        updated_balances = service.redeem_comp_off_credits(
            employee_id=sample_employee.id,
            credits_to_redeem=Decimal("1.0"),
        )
        
        assert len(updated_balances) == 1
        assert updated_balances[0].id == old_balance.id  # Oldest balance used first
        assert updated_balances[0].credits_available == Decimal("0.0")  # Fully used
        
        # Check that newer balance is untouched
        db_session.refresh(new_balance)
        assert new_balance.credits_available == Decimal("0.5")
    
    def test_create_comp_off_redemption_request(self, db_session, employee_with_manager):
        """Test creating a comp-off redemption request"""
        service = CompOffService(db_session)
        
        # Create comp-off balance
        balance = CompOffBalance(
            employee_id=employee_with_manager.id,
            earned_date=date.today() - timedelta(days=30),
            work_date=date.today() - timedelta(days=30),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("1.0"),
            hours_worked=Decimal("8.0"),
            expires_on=date.today() + timedelta(days=60),
            is_active=True,
        )
        db_session.add(balance)
        db_session.commit()
        
        # Create workflow definition
        workflow_def = WorkflowDefinition(
            workflow_type=WorkflowType.COMP_OFF_REDEMPTION,
            name="Test Comp-Off Redemption",
            approval_chain={"chain": [{"level": 1, "approver_type": "MANAGER", "required": True}]},
            is_active=True,
            created_by_id=employee_with_manager.id,
        )
        db_session.add(workflow_def)
        db_session.commit()
        
        workflow = service.create_comp_off_redemption_request(
            employee_id=employee_with_manager.id,
            redemption_date=date.today() + timedelta(days=7),
            credits_to_redeem=Decimal("0.5"),
            reason="Need time off for personal work",
        )
        
        assert workflow.id is not None
        assert workflow.data["credits_to_redeem"] == 0.5
        assert workflow.data["reason"] == "Need time off for personal work"
    
    def test_create_comp_off_redemption_insufficient_credits(self, db_session, employee_with_manager):
        """Test creating redemption request with insufficient credits"""
        service = CompOffService(db_session)
        
        # No comp-off balances created
        
        with pytest.raises(ValueError, match="Insufficient comp-off credits"):
            service.create_comp_off_redemption_request(
                employee_id=employee_with_manager.id,
                redemption_date=date.today() + timedelta(days=7),
                credits_to_redeem=Decimal("1.0"),
                reason="Test",
            )


class TestCompOffAutomationService:
    """Test cases for CompOffAutomationService"""
    
    def test_process_daily_comp_off_calculations_weekend(self, db_session, sample_employee):
        """Test daily comp-off calculations for weekend work"""
        service = CompOffAutomationService(db_session)
        
        # Create punch record for Saturday work
        saturday = date(2025, 1, 4)  # Saturday
        punch_record = PunchRecord(
            employee_id=sample_employee.id,
            date=saturday,
            punch_in=datetime.combine(saturday, datetime.min.time()) + timedelta(hours=9),
            punch_out=datetime.combine(saturday, datetime.min.time()) + timedelta(hours=18),
            total_hours=Decimal("9.0"),
            punch_status="VALID",
        )
        db_session.add(punch_record)
        db_session.commit()
        
        # Process comp-off calculations
        result = service.process_daily_comp_off_calculations(saturday)
        
        assert result["processed_date"] == saturday.isoformat()
        assert result["total_punch_records"] == 1
        assert result["comp_off_eligible_records"] == 1
        assert result["comp_off_credits_created"] == 1
        assert result["total_credits_earned"] == Decimal("1.0")
    
    def test_process_daily_comp_off_calculations_weekday(self, db_session, sample_employee):
        """Test daily comp-off calculations for weekday (should skip)"""
        service = CompOffAutomationService(db_session)
        
        # Create punch record for Tuesday work
        tuesday = date(2025, 1, 7)  # Tuesday
        punch_record = PunchRecord(
            employee_id=sample_employee.id,
            date=tuesday,
            punch_in=datetime.combine(tuesday, datetime.min.time()) + timedelta(hours=9),
            punch_out=datetime.combine(tuesday, datetime.min.time()) + timedelta(hours=18),
            total_hours=Decimal("9.0"),
            punch_status="VALID",
        )
        db_session.add(punch_record)
        db_session.commit()
        
        # Process comp-off calculations
        result = service.process_daily_comp_off_calculations(tuesday)
        
        assert "is not a holiday or weekend" in result["message"]
        assert result["comp_off_eligible_records"] == 0
    
    def test_expire_old_comp_off_credits(self, db_session, sample_employee):
        """Test expiring old comp-off credits"""
        service = CompOffAutomationService(db_session)
        
        # Create expired balance
        expired_balance = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=100),
            work_date=date.today() - timedelta(days=100),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("0.5"),  # Partially used
            hours_worked=Decimal("8.0"),
            expires_on=date.today() - timedelta(days=10),  # Already expired
            is_expired=False,
            is_active=True,
        )
        db_session.add(expired_balance)
        db_session.commit()
        
        # Expire old credits
        result = service.expire_old_comp_off_credits()
        
        assert result["expired_count"] == 1
        assert result["total_credits_expired"] == Decimal("0.5")
        assert str(sample_employee.id) in result["affected_employees"]
        
        # Check that balance is marked as expired
        db_session.refresh(expired_balance)
        assert expired_balance.is_expired is True
        assert expired_balance.credits_available == Decimal("0.0")
    
    def test_generate_comp_off_expiry_reminders(self, db_session, sample_employee):
        """Test generating expiry reminders"""
        service = CompOffAutomationService(db_session)
        
        # Create balance expiring soon
        expiring_balance = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=70),
            work_date=date.today() - timedelta(days=70),
            credits_earned=Decimal("1.0"),
            credits_available=Decimal("1.0"),
            hours_worked=Decimal("8.0"),
            expires_on=date.today() + timedelta(days=15),  # Expires in 15 days
            is_expired=False,
            is_active=True,
        )
        db_session.add(expiring_balance)
        db_session.commit()
        
        # Generate reminders
        reminders = service.generate_comp_off_expiry_reminders(days_ahead=30)
        
        assert len(reminders) == 1
        assert reminders[0]["employee_id"] == str(sample_employee.id)
        assert reminders[0]["expiring_credits"] == 1.0
        assert reminders[0]["days_until_expiry"] == 15
        assert "expiring on" in reminders[0]["message"]


class TestWorkflowEdgeCases:
    """Test edge cases and error scenarios"""
    
    def test_workflow_without_approvers(self, db_session, sample_employee):
        """Test workflow where employee has no manager"""
        service = WorkflowService(db_session)
        
        # Create workflow definition
        workflow_def = WorkflowDefinition(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            name="Test No Manager Workflow",
            approval_chain={"chain": [{"level": 1, "approver_type": "MANAGER", "required": True}]},
            is_active=True,
            created_by_id=sample_employee.id,
        )
        db_session.add(workflow_def)
        db_session.commit()
        
        # Employee has no manager assigned
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=sample_employee.id,
            title="Test No Manager",
            data={"test": "data"},
        )
        
        # Submitting should handle missing manager gracefully
        submitted_workflow = service.submit_workflow(workflow_instance.id)
        
        # Should still be submitted but may not have approval steps
        assert submitted_workflow.status in [WorkflowStatus.SUBMITTED, WorkflowStatus.IN_PROGRESS]
    
    def test_duplicate_workflow_submission(self, db_session, sample_workflow_definition, employee_with_manager):
        """Test that workflow can't be submitted twice"""
        service = WorkflowService(db_session)
        
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Duplicate Submission",
            data={"test": "data"},
        )
        
        # Submit first time
        service.submit_workflow(workflow_instance.id)
        
        # Submit second time should raise error
        with pytest.raises(ValueError, match="Workflow can only be submitted from DRAFT status"):
            service.submit_workflow(workflow_instance.id)
    
    def test_approve_already_processed_step(self, db_session, sample_workflow_definition, employee_with_manager, sample_manager):
        """Test approving an already processed step"""
        service = WorkflowService(db_session)
        
        # Create and submit workflow
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Double Approval",
            data={"test": "data"},
        )
        service.submit_workflow(workflow_instance.id)
        
        # Get approval step
        approval_step = db_session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id == workflow_instance.id
        ).first()
        
        # Process approval first time
        service.process_approval(
            approval_step_id=approval_step.id,
            action=ApprovalAction.APPROVE,
            approver_id=sample_manager.id,
        )
        
        # Try to process again
        with pytest.raises(ValueError, match="Approval step already processed"):
            service.process_approval(
                approval_step_id=approval_step.id,
                action=ApprovalAction.REJECT,
                approver_id=sample_manager.id,
            )
    
    def test_unauthorized_approval(self, db_session, sample_workflow_definition, employee_with_manager, sample_employee):
        """Test unauthorized user trying to approve"""
        service = WorkflowService(db_session)
        
        # Create and submit workflow
        workflow_instance = service.initiate_workflow(
            workflow_type=WorkflowType.ATTENDANCE_REGULARIZATION,
            requester_id=employee_with_manager.id,
            title="Test Unauthorized Approval",
            data={"test": "data"},
        )
        service.submit_workflow(workflow_instance.id)
        
        # Get approval step
        approval_step = db_session.query(ApprovalStep).filter(
            ApprovalStep.workflow_instance_id == workflow_instance.id
        ).first()
        
        # Try to approve with wrong user
        with pytest.raises(ValueError, match="Not authorized to approve this step"):
            service.process_approval(
                approval_step_id=approval_step.id,
                action=ApprovalAction.APPROVE,
                approver_id=sample_employee.id,  # Not the assigned approver
            )
    
    def test_comp_off_balance_duplicate_work_date(self, db_session, sample_employee):
        """Test creating duplicate comp-off balance for same work date"""
        service = CompOffService(db_session)
        
        work_date = date(2025, 1, 4)  # Saturday
        
        # Create first balance
        balance1 = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=work_date,
            hours_worked=Decimal("8.0"),
            is_weekend=True,
        )
        
        # Try to create second balance for same date
        balance2 = service.calculate_comp_off_credits(
            employee_id=sample_employee.id,
            work_date=work_date,
            hours_worked=Decimal("9.0"),
            is_weekend=True,
        )
        
        # Should return existing balance, not create new one
        assert balance2.id == balance1.id
        assert balance2.credits_earned == balance1.credits_earned
    
    def test_redeem_more_credits_than_available(self, db_session, sample_employee):
        """Test redeeming more credits than available"""
        service = CompOffService(db_session)
        
        # Create small balance
        balance = CompOffBalance(
            employee_id=sample_employee.id,
            earned_date=date.today() - timedelta(days=30),
            work_date=date.today() - timedelta(days=30),
            credits_earned=Decimal("0.5"),
            credits_available=Decimal("0.5"),
            hours_worked=Decimal("6.0"),
            expires_on=date.today() + timedelta(days=60),
            is_active=True,
        )
        db_session.add(balance)
        db_session.commit()
        
        # Try to redeem more than available
        updated_balances = service.redeem_comp_off_credits(
            employee_id=sample_employee.id,
            credits_to_redeem=Decimal("1.0"),  # More than available 0.5
        )
        
        # Should only redeem what's available
        assert len(updated_balances) == 1
        assert updated_balances[0].credits_available == Decimal("0.0")
        assert updated_balances[0].credits_used == Decimal("0.5")


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v", "--tb=short"])