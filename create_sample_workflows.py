"""
Create sample workflow data for testing
"""
import asyncio
from datetime import datetime, timedelta
from src.db.database import get_async_session
from src.models.workflow_system import WorkflowDefinition, WorkflowInstance, ApprovalStep, WorkflowType, WorkflowStatus
from src.models.employee import Employee
from sqlalchemy import select

async def create_sample_workflows():
    """Create sample workflow definitions and instances"""
    
    async for session in get_async_session():
        try:
            # Get a sample employee (requester)
            employee_query = select(Employee).limit(1)
            employee_result = await session.execute(employee_query)
            sample_employee = employee_result.scalar_one_or_none()
            
            if not sample_employee:
                print("❌ No employees found. Please create some employees first.")
                return
            
            # Create workflow definitions
            comp_off_definition = WorkflowDefinition(
                name="Comp-Off Redemption Approval",
                workflow_type=WorkflowType.COMP_OFF_REDEMPTION,
                description="Standard comp-off redemption approval process",
                version="1.0",
                max_approval_days=7,
                requires_hr_approval=True,
                allow_self_approval=False,
                approval_chain={
                    "chain": [
                        {
                            "level": 1,
                            "name": "Manager Approval",
                            "approver_type": "MANAGER",
                            "required": True,
                            "can_delegate": True,
                            "due_days": 3
                        },
                        {
                            "level": 2,
                            "name": "HR Approval",
                            "approver_type": "HR",
                            "required": True,
                            "can_delegate": False,
                            "due_days": 2
                        }
                    ]
                },
                is_active=True
            )
            
            leave_definition = WorkflowDefinition(
                name="Leave Request Approval",
                workflow_type=WorkflowType.LEAVE_REQUEST,
                description="Standard leave request approval process",
                version="1.0",
                max_approval_days=5,
                requires_hr_approval=False,
                allow_self_approval=False,
                approval_chain={
                    "chain": [
                        {
                            "level": 1,
                            "name": "Manager Approval",
                            "approver_type": "MANAGER",
                            "required": True,
                            "can_delegate": True,
                            "due_days": 3
                        }
                    ]
                },
                is_active=True
            )
            
            session.add_all([comp_off_definition, leave_definition])
            await session.flush()
            
            # Create workflow instances
            comp_off_instance = WorkflowInstance(
                workflow_definition_id=comp_off_definition.id,
                requester_id=sample_employee.id,
                title="Comp-off for weekend work on Jan 15, 2025",
                status=WorkflowStatus.IN_PROGRESS,
                priority="NORMAL",
                is_urgent=False,
                current_level=1,
                data={
                    "comp_off_date": "2025-01-15",
                    "work_date": "2025-01-12",
                    "reason": "Weekend project deployment",
                    "hours_worked": 8
                },
                reference_type="comp_off_balance",
                created_at=datetime.utcnow() - timedelta(days=2),
                submitted_at=datetime.utcnow() - timedelta(days=2)
            )
            
            leave_instance = WorkflowInstance(
                workflow_definition_id=leave_definition.id,
                requester_id=sample_employee.id,
                title="Personal Leave - Jan 20-22, 2025",
                status=WorkflowStatus.APPROVED,
                priority="NORMAL",
                is_urgent=False,
                current_level=1,
                data={
                    "leave_type": "PERSONAL",
                    "start_date": "2025-01-20",
                    "end_date": "2025-01-22",
                    "reason": "Personal work",
                    "days_requested": 3
                },
                reference_type="leave_application",
                created_at=datetime.utcnow() - timedelta(days=5),
                submitted_at=datetime.utcnow() - timedelta(days=5),
                completed_at=datetime.utcnow() - timedelta(days=3)
            )
            
            session.add_all([comp_off_instance, leave_instance])
            await session.flush()
            
            # Create approval steps
            from src.models.workflow_system import ApprovalStepStatus
            
            comp_off_step1 = ApprovalStep(
                workflow_instance_id=comp_off_instance.id,
                step_level=1,
                step_name="Manager Approval",
                approver_type="MANAGER",
                assigned_to_id=sample_employee.id,  # Using same employee for demo
                status=ApprovalStepStatus.PENDING,
                is_required=True,
                can_delegate=True,
                due_days=3,
                assigned_at=datetime.utcnow() - timedelta(days=2),
                due_date=datetime.utcnow() + timedelta(days=1)
            )
            
            comp_off_step2 = ApprovalStep(
                workflow_instance_id=comp_off_instance.id,
                step_level=2,
                step_name="HR Approval",
                approver_type="HR",
                assigned_to_id=sample_employee.id,  # Using same employee for demo
                status=ApprovalStepStatus.PENDING,
                is_required=True,
                can_delegate=False,
                due_days=2,
                assigned_at=datetime.utcnow() - timedelta(days=2)
            )
            
            leave_step1 = ApprovalStep(
                workflow_instance_id=leave_instance.id,
                step_level=1,
                step_name="Manager Approval",
                approver_type="MANAGER",
                assigned_to_id=sample_employee.id,
                status=ApprovalStepStatus.APPROVED,
                comments="Approved. Have a good break!",
                is_required=True,
                can_delegate=True,
                due_days=3,
                assigned_at=datetime.utcnow() - timedelta(days=5),
                due_date=datetime.utcnow() - timedelta(days=2),
                responded_at=datetime.utcnow() - timedelta(days=3)
            )
            
            session.add_all([comp_off_step1, comp_off_step2, leave_step1])
            
            await session.commit()
            print("✅ Sample workflow data created successfully!")
            print(f"   - Created 2 workflow definitions")
            print(f"   - Created 2 workflow instances") 
            print(f"   - Created 3 approval steps")
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error creating sample data: {e}")
        finally:
            break

if __name__ == "__main__":
    asyncio.run(create_sample_workflows())