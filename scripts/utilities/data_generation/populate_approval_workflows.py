#!/usr/bin/env python3
"""
Comprehensive script to populate all approval workflows in the HRMS system.

This script creates all necessary approval workflows and their steps for:
- Leave Requests
- Comp-off Credits and Avail Requests
- Timesheet Approvals
- Overtime Requests
- Expense Claims
- Regularization Requests
- General Approval Workflows

Run this script to set up a complete approval system.
"""

import asyncio
import sys
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select

from src.core.config import get_settings
from src.db.database import AsyncSessionLocal
from src.models.approval import ApprovalType, ApprovalWorkflow, ApprovalWorkflowStep
from src.models.rbac import Role


async def get_role_ids(session):
    """Get role UUIDs from the database"""
    role_query = await session.execute(select(Role))
    roles = role_query.scalars().all()

    role_map = {}
    for role in roles:
        role_map[role.name.lower()] = role.id

    print(f"Available roles: {list(role_map.keys())}")
    return role_map


async def clear_existing_workflows(session):
    """Clear existing workflows to avoid conflicts"""
    print("Clearing existing workflows...")

    # Delete workflow steps first (foreign key constraint)
    await session.execute(delete(ApprovalWorkflowStep))
    await session.execute(delete(ApprovalWorkflow))
    await session.commit()

    print("Existing workflows cleared")


async def populate_approval_workflows():
    """Populate all approval workflows"""

    async with AsyncSessionLocal() as session:
        try:
            print("Starting approval workflows population...")
            print("=" * 60)

            # Get role IDs
            role_map = await get_role_ids(session)

            # Ensure we have required roles
            required_roles = ["manager", "hr_manager", "admin"]
            missing_roles = [role for role in required_roles if role not in role_map]
            if missing_roles:
                print(f"Missing required roles: {missing_roles}")
                return False

            # Clear existing workflows
            await clear_existing_workflows(session)

            # Define all workflows with their steps
            workflows_config = [
                # 1. Comp-off Credit Requests (from WO/weekend work)
                {
                    "id": 1,
                    "name": "compoff_credit",
                    "description": "Approval workflow for comp-off credit requests from WO/weekend/holiday work",
                    "approval_type": ApprovalType.COMPOFF,
                    "model_name": "CompoffCreditRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        }
                    ],
                },
                # 2. Comp-off Avail Requests (using earned credits)
                {
                    "id": 2,
                    "name": "avail_compoff",
                    "description": "Approval workflow for comp-off leave applications",
                    "approval_type": ApprovalType.COMPOFF,
                    "model_name": "CompoffAvailRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        }
                    ],
                },
                # 3. Leave Requests (annual, sick, personal, etc.)
                {
                    "id": 3,
                    "name": "leave_request",
                    "description": "Approval workflow for employee leave applications",
                    "approval_type": ApprovalType.LEAVE_REQUEST,
                    "model_name": "LeaveApplication",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        }
                    ],
                },
                # 4. Emergency Leave (expedited process)
                {
                    "id": 4,
                    "name": "emergency_leave",
                    "description": "Expedited approval workflow for emergency leave requests",
                    "approval_type": ApprovalType.LEAVE_REQUEST,
                    "model_name": "LeaveApplication",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        },
                        {
                            "step_order": 2,
                            "role": "hr_manager",
                            "name": "HR Review",
                            "required": False,
                        },
                    ],
                },
                # 5. Timesheet Approvals
                {
                    "id": 5,
                    "name": "timesheet_approval",
                    "description": "Approval workflow for employee timesheets",
                    "approval_type": ApprovalType.TIMESHEET,
                    "model_name": "Timesheet",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Review",
                            "required": True,
                        }
                    ],
                },
                # 6. Overtime Requests
                {
                    "id": 6,
                    "name": "overtime_request",
                    "description": "Approval workflow for overtime work requests",
                    "approval_type": ApprovalType.OVERTIME,
                    "model_name": "OvertimeRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        }
                    ],
                },
                # 7. Bulk Overtime (higher threshold)
                {
                    "id": 7,
                    "name": "bulk_overtime",
                    "description": "Approval workflow for bulk overtime requests (>20 hours/month)",
                    "approval_type": ApprovalType.OVERTIME,
                    "model_name": "OvertimeRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        },
                        {
                            "step_order": 2,
                            "role": "hr_manager",
                            "name": "HR Approval",
                            "required": True,
                        },
                    ],
                },
                # 8. Expense Claims
                {
                    "id": 8,
                    "name": "expense_claim",
                    "description": "Approval workflow for employee expense reimbursements",
                    "approval_type": ApprovalType.EXPENSE,
                    "model_name": "ExpenseClaim",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        }
                    ],
                },
                # 9. High-value Expenses (>$1000)
                {
                    "id": 9,
                    "name": "high_value_expense",
                    "description": "Approval workflow for high-value expense claims",
                    "approval_type": ApprovalType.EXPENSE,
                    "model_name": "ExpenseClaim",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Pre-Approval",
                            "required": True,
                        },
                        {
                            "step_order": 2,
                            "role": "hr_manager",
                            "name": "HR Final Approval",
                            "required": True,
                        },
                    ],
                },
                # 10. Regularization Requests (punch corrections)
                {
                    "id": 10,
                    "name": "regularization_request",
                    "description": "Approval workflow for attendance regularization requests",
                    "approval_type": ApprovalType.REGULARISATION,
                    "model_name": "RegularizationRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Approval",
                            "required": True,
                        }
                    ],
                },
                # 11. Bulk Regularization (multiple days)
                {
                    "id": 11,
                    "name": "bulk_regularization",
                    "description": "Approval workflow for bulk regularization requests (>3 days)",
                    "approval_type": ApprovalType.REGULARISATION,
                    "model_name": "RegularizationRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Review",
                            "required": True,
                        },
                        {
                            "step_order": 2,
                            "role": "hr_manager",
                            "name": "HR Approval",
                            "required": True,
                        },
                    ],
                },
                # 12. General Approval (miscellaneous requests)
                {
                    "id": 12,
                    "name": "general_request",
                    "description": "General approval workflow for miscellaneous employee requests",
                    "approval_type": ApprovalType.GENERAL,
                    "model_name": "GeneralRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Review",
                            "required": True,
                        }
                    ],
                },
                # 13. Policy Exception Requests
                {
                    "id": 13,
                    "name": "policy_exception",
                    "description": "Approval workflow for policy exception requests",
                    "approval_type": ApprovalType.GENERAL,
                    "model_name": "PolicyExceptionRequest",
                    "steps": [
                        {
                            "step_order": 1,
                            "role": "manager",
                            "name": "Manager Review",
                            "required": True,
                        },
                        {
                            "step_order": 2,
                            "role": "hr_manager",
                            "name": "HR Policy Review",
                            "required": True,
                        },
                        {
                            "step_order": 3,
                            "role": "admin",
                            "name": "Admin Final Approval",
                            "required": True,
                        },
                    ],
                },
            ]

            # Create workflows and their steps
            created_workflows = 0
            created_steps = 0

            for workflow_config in workflows_config:
                print(f"\nCreating workflow: {workflow_config['name']}")

                # Create workflow
                workflow = ApprovalWorkflow(
                    id=workflow_config["id"],
                    name=workflow_config["name"],
                    description=workflow_config["description"],
                    approval_type=workflow_config["approval_type"],
                    model_name=workflow_config["model_name"],
                    is_active=True,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )

                session.add(workflow)
                created_workflows += 1

                # Create workflow steps
                step_id = workflow_config["id"] * 10  # Ensure unique step IDs
                for step_config in workflow_config["steps"]:
                    role_name = step_config["role"]
                    if role_name not in role_map:
                        print(f"Warning: Role '{role_name}' not found, skipping step")
                        continue

                    step = ApprovalWorkflowStep(
                        id=step_id,
                        workflow_id=workflow_config["id"],
                        step_order=step_config["step_order"],
                        approver_role_id=role_map[role_name],
                        step_name=step_config["name"],
                        is_required=step_config["required"],
                        is_active=True,
                        created_at=datetime.utcnow(),
                    )

                    session.add(step)
                    created_steps += 1
                    step_id += 1

                    print(
                        f"   Step {step_config['step_order']}: {step_config['name']} ({role_name})"
                    )

            # Commit all changes
            await session.commit()

            print(f"\nSUCCESS!")
            print(f"Created {created_workflows} approval workflows")
            print(f"Created {created_steps} workflow steps")
            print(f"All approval workflows have been populated successfully!")

            # Verify creation
            print(f"\nVerification:")
            workflow_count = await session.execute(select(ApprovalWorkflow))
            step_count = await session.execute(select(ApprovalWorkflowStep))

            print(f"   Total workflows in DB: {len(workflow_count.scalars().all())}")
            print(f"   Total steps in DB: {len(step_count.scalars().all())}")

            return True

        except Exception as e:
            print(f"Error populating workflows: {e}")
            import traceback

            traceback.print_exc()
            await session.rollback()
            return False


if __name__ == "__main__":
    print("HRMS Approval Workflows Population Script")
    print("=" * 50)

    # Run the population
    success = asyncio.run(populate_approval_workflows())

    if success:
        print(f"\nScript completed successfully!")
        print(f"All approval workflows are now ready for use.")
        print(f"\nUsage:")
        print(f"   - compoff_credit: Automatically triggered on WO/weekend punch-out")
        print(f"   - avail_compoff: Used for comp-off leave requests")
        print(f"   - leave_request: Standard leave applications")
        print(f"   - regularization_request: Attendance corrections")
        print(f"   - expense_claim: Expense reimbursements")
        print(f"   - overtime_request: Overtime work approvals")
        print(f"   - And 7 more specialized workflows...")
        sys.exit(0)
    else:
        print(f"\nScript failed!")
        sys.exit(1)
