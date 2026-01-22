from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.db.database import get_async_session
from src.models.approval import ApprovalRequest, ApprovalStatus, ApprovalWorkflowStep
from src.schemas.approval_schemas import (
    ApprovalInboxItem,
    ApprovalStatusUpdate,
    ApproverDetails,
    RequesterDetails,
)
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/approvals", tags=["Approval Requests"])


@router.get("/inbox")
@handle_service_errors("Get approval inbox")
async def get_inbox(session: AsyncSession = Depends(get_async_session)):
    from src.models.employee import Employee
    from src.models.rbac import Role

    # Join with Employee to get requester details and workflow steps to get current approver
    result = await session.execute(
        select(ApprovalRequest, Employee, ApprovalWorkflowStep, Role)
        .join(Employee, ApprovalRequest.requester_id == Employee.id)
        .join(
            ApprovalWorkflowStep,
            (ApprovalWorkflowStep.workflow_id == ApprovalRequest.workflow_id)
            & (ApprovalWorkflowStep.step_order == ApprovalRequest.current_step),
        )
        .join(Role, ApprovalWorkflowStep.approver_role_id == Role.id)
        .order_by(ApprovalRequest.created_at.desc())
    )
    request_data = result.all()

    def build_subject(req: ApprovalRequest) -> str:
        if req.entity_type == "compoff" or req.entity_type == "compoff_credit":
            return "Comp-Off Credit Approval"
        elif req.entity_type == "leave" or req.entity_type == "compoff_avail":
            return "Comp-Off Avail Request"
        elif req.entity_type == "regularization":
            return "Punch Regularization"
        elif req.entity_type == "regularization_revocation":
            return "Revoke Regularization"
        else:
            return "Approval Request"

    inbox_items = []
    for req, requester, workflow_step, approver_role in request_data:
        # Get current approver details by finding employee with the approver role
        from src.models.employee import EmployeeRole

        approver_result = await session.execute(
            select(Employee)
            .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
            .where(EmployeeRole.role_id == approver_role.id, EmployeeRole.is_active == True)
            .limit(1)
        )
        current_approver = approver_result.scalar_one_or_none()

        inbox_items.append(
            ApprovalInboxItem(
                id=req.id,
                requester_id=req.requester_id,
                subject=build_subject(req),
                entity_type=req.entity_type,
                date=req.created_at.date(),
                requester_details=RequesterDetails(
                    employee_id=requester.id,
                    employee_name=f"{requester.first_name} {requester.last_name}",
                    email=requester.email,
                ),
                approver_details=ApproverDetails(
                    employee_id=current_approver.id if current_approver else None,
                    employee_name=(
                        f"{current_approver.first_name} {current_approver.last_name}"
                        if current_approver
                        else None
                    ),
                    role_name=approver_role.display_name or approver_role.name,
                ),
            )
        )

    return APIResponse.success(data=inbox_items, message="Approval inbox retrieved successfully")


from fastapi import HTTPException

from src.models.approval import ApprovalRequest, ApprovalStatus


@router.get("/{approval_id}")
@handle_service_errors("Get approval details")
async def get_approval_details(
    approval_id: int,
    session: AsyncSession = Depends(get_async_session),
    current_user=Depends(get_current_user),
):
    """Get approval request details by ID"""
    # Validate approval_id format
    validate.validate_positive_number(approval_id, "Approval ID")

    result = await session.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id))
    request = result.scalar_one_or_none()

    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    # Get requester details
    from src.models.employee import Employee

    requester_result = await session.execute(
        select(Employee).where(Employee.id == request.requester_id)
    )
    requester = requester_result.scalar_one_or_none()

    # Build response based on entity type
    response_data = {
        "id": request.id,
        "entity_type": request.entity_type,
        "status": request.status.value,
        "created_at": request.created_at.isoformat(),
        "requester": {
            "id": str(request.requester_id),
            "name": (
                f"{requester.first_name} {requester.last_name}" if requester else "Unknown User"
            ),
            "email": requester.email if requester else None,
            "employee_id": requester.employee_id if requester else None,
        },
        "data": {},  # We'll populate this based on entity type
    }

    # Add type-specific information with detailed data
    if request.entity_type.lower() in ["compoff", "compoff_credit"]:
        # Get comp-off credit request details
        from src.models.compoff import CompoffCreditRequest

        credit_result = await session.execute(
            select(CompoffCreditRequest).where(
                CompoffCreditRequest.approval_request_id == request.id
            )
        )
        credit_request = credit_result.scalar_one_or_none()

        if credit_request:
            response_data.update(
                {
                    "type": "Comp-Off Credit Approval",
                    "message": f"Employee worked {credit_request.hours_worked} hours on {credit_request.work_date.strftime('%Y-%m-%d')} ({credit_request.work_type.replace('_', ' ').title()}) and earned {credit_request.credit_amount} comp-off credit(s).",
                    "details": {
                        "work_date": credit_request.work_date.isoformat(),
                        "hours_worked": float(credit_request.hours_worked),
                        "credit_amount": float(credit_request.credit_amount),
                        "work_type": credit_request.work_type,
                        "reason": credit_request.reason,
                    },
                }
            )
        else:
            response_data.update(
                {
                    "type": "Comp-Off Credit Approval",
                    "message": "Employee worked overtime and earned comp-off credit. Please review and approve.",
                }
            )

    elif request.entity_type.lower() in ["leave", "compoff_avail"]:
        # Get comp-off avail request details
        from src.models.compoff import CompoffAvailRequest

        avail_result = await session.execute(
            select(CompoffAvailRequest).where(CompoffAvailRequest.approval_request_id == request.id)
        )
        avail_request = avail_result.scalar_one_or_none()

        if avail_request:
            response_data.update(
                {
                    "type": "Comp-Off Avail Request",
                    "message": f"Employee is requesting to use {avail_request.credits_requested} comp-off credit(s) from {avail_request.start_date.strftime('%Y-%m-%d')} to {avail_request.end_date.strftime('%Y-%m-%d')}.",
                    "details": {
                        "start_date": avail_request.start_date.isoformat(),
                        "end_date": avail_request.end_date.isoformat(),
                        "credits_requested": float(avail_request.credits_requested),
                        "reason": avail_request.reason,
                        "total_days": (avail_request.end_date - avail_request.start_date).days + 1,
                    },
                }
            )
        else:
            response_data.update(
                {
                    "type": "Comp-Off Avail Request",
                    "message": "Employee is requesting to use comp-off credits. Please review and approve.",
                }
            )

    elif request.entity_type.lower() == "regularization":
        # Get regularization request details
        from src.models.regularization import RegularizationRequest

        reg_result = await session.execute(
            select(RegularizationRequest).where(
                RegularizationRequest.approval_request_id == request.id
            )
        )
        reg_request = reg_result.scalar_one_or_none()

        if reg_request:
            response_data.update(
                {
                    "type": "Attendance Regularization",
                    "message": f"Employee is requesting regularization for {reg_request.regularization_date.strftime('%Y-%m-%d')} due to {(reg_request.reason_code.value if hasattr(reg_request.reason_code, 'value') else str(reg_request.reason_code)).replace('_', ' ').title()}.",
                    "details": {
                        "regularization_date": reg_request.regularization_date.isoformat(),
                        "reason_code": (
                            reg_request.reason_code.value
                            if hasattr(reg_request.reason_code, "value")
                            else str(reg_request.reason_code)
                        ),
                        "employee_comment": reg_request.employee_comment,
                        "proposed_punch_in": (
                            reg_request.proposed_punch_in.strftime("%H:%M")
                            if reg_request.proposed_punch_in
                            else None
                        ),
                        "proposed_punch_out": (
                            reg_request.proposed_punch_out.strftime("%H:%M")
                            if reg_request.proposed_punch_out
                            else None
                        ),
                        "payroll_cycle": f"{reg_request.payroll_cycle_year}-{reg_request.payroll_cycle_month:02d}",
                    },
                }
            )
    elif request.entity_type.lower() == "regularization_revocation":
        # Get regularization request details
        from src.models.regularization import RegularizationRequest, RegularizationStatus

        # For revocation, we find the request where hash(str(id)) matches entity_id
        reg_result = await session.execute(
            select(RegularizationRequest).where(
                RegularizationRequest.status == RegularizationStatus.REVOKE_PENDING
            )
        )
        # That's not precise enough. Let's use the hash logic again or search all REVOKE_PENDING
        # Better: find the request that was recently updated to REVOKE_PENDING for this requester
        reg_requests = reg_result.scalars().all()
        reg_request = None
        for r in reg_requests:
            if r.id.int % 2147483647 == request.entity_id:
                reg_request = r
                break

        if reg_request:
            response_data.update(
                {
                    "type": "Revoke Regularization",
                    "message": f"Employee is requesting to REVOKE their approved regularization for {reg_request.regularization_date.strftime('%Y-%m-%d')}.",
                    "details": {
                        "regularization_date": reg_request.regularization_date.isoformat(),
                        "reason_code": (
                            reg_request.reason_code.value
                            if hasattr(reg_request.reason_code, "value")
                            else str(reg_request.reason_code)
                        ),
                        "original_comment": reg_request.employee_comment,
                        "approved_punch_in": (
                            reg_request.approved_punch_in.strftime("%H:%M")
                            if reg_request.approved_punch_in
                            else None
                        ),
                        "approved_punch_out": (
                            reg_request.approved_punch_out.strftime("%H:%M")
                            if reg_request.approved_punch_out
                            else None
                        ),
                    },
                }
            )
        else:
            response_data.update(
                {
                    "type": "Revoke Regularization",
                    "message": "Employee is requesting to revoke an approved regularization. Please review and approve.",
                }
            )

    return APIResponse.success(
        data=response_data, message="Approval details retrieved successfully"
    )


@router.post("/update-status")
@handle_db_transaction(
    commit_transaction=True, success_message="Approval status updated successfully"
)
@handle_service_errors("Update approval status")
async def update_approval_status(
    data: ApprovalStatusUpdate,
    session: AsyncSession = Depends(get_async_session),
    current_user=Depends(get_current_user),
):
    # Validate input data
    validate.validate_positive_number(data.approval_request_id, "Approval request ID")
    validate.validate_required_field(data.new_status, "Status")

    result = await session.execute(
        select(ApprovalRequest).where(ApprovalRequest.id == data.approval_request_id)
    )
    request = result.scalar_one_or_none()

    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    entity_type = request.entity_type.lower()
    new_status = ApprovalStatus[data.new_status]

    # Update approval request comments
    if data.comments:
        request.comments = data.comments

    # ROUTE TO SERVICE FUNCTION BASED ON TYPE
    if entity_type == "compoff":
        from src.services.compoff_service import (
            handle_approval_status_change as handle_compoff_credit,
        )

        await handle_compoff_credit(session, data.approval_request_id, new_status, current_user.id)

    elif entity_type == "leave":
        from src.services.compoff_service import (
            handle_approval_status_change as handle_avail_compoff,
        )

        await handle_avail_compoff(session, data.approval_request_id, new_status, current_user.id)

        await handle_regularization(session, data.approval_request_id, new_status, current_user.id, data.comments)

    elif entity_type == "regularization_revocation":
        from src.services.regularization_service import (
            handle_approval_status_change as handle_regularization,
        )

        await handle_regularization(session, data.approval_request_id, new_status, current_user.id, data.comments, is_revocation=True)

    elif entity_type == "hr_override":
        from src.services.hr_punch_override_service import HrPunchOverrideService

        override_service = HrPunchOverrideService(session)
        await override_service.handle_approval_status_change(
            approval_request_id=data.approval_request_id,
            new_status=new_status,
            approver_id=current_user.id,
            decision_reason=data.comments,
        )

    else:
        raise HTTPException(status_code=400, detail=f"Unknown entity_type: {entity_type}")

    # Send email notification for approval status change
    try:
        from src.services.workflow_email_service import WorkflowEmailService

        email_service = WorkflowEmailService(session)
        await email_service.send_approval_status_update(
            approval_request=request,
            new_status=data.new_status,
            comments=getattr(data, "comments", None),
            approver=current_user,
        )
    except Exception as e:
        # Log email error but don't fail the approval
        import logging

        logger = logging.getLogger(__name__)
        logger.error(f"Failed to send approval email notification: {str(e)}")

    return {"approval_request_id": data.approval_request_id, "new_status": data.new_status}


@router.post("/{approval_id}/action")
@handle_db_transaction(
    commit_transaction=True, success_message="Approval action processed successfully"
)
@handle_service_errors("Process approval action")
async def process_approval_action(
    approval_id: int,
    action_data: dict,
    session: AsyncSession = Depends(get_async_session),
    current_user=Depends(get_current_user),
):
    """Process approval action (approve/reject) with comments"""
    # Validate input parameters
    validate.validate_positive_number(approval_id, "Approval ID")
    validate.validate_required_field(action_data, "Action data")

    # Validate action
    action = action_data.get("action", "").upper()
    validate.validate_choice(action, ["APPROVE", "REJECT"], "Action")

    comments = action_data.get("comments", "")

    # Convert to the status update format
    status = "APPROVED" if action == "APPROVE" else "REJECTED"
    update_data = ApprovalStatusUpdate(approval_request_id=approval_id, new_status=status)

    # Get the request to determine entity type
    result = await session.execute(select(ApprovalRequest).where(ApprovalRequest.id == approval_id))
    request = result.scalar_one_or_none()

    if not request:
        raise HTTPException(status_code=404, detail="Approval request not found")

    entity_type = request.entity_type.lower()
    new_status = ApprovalStatus[status]

    # Store comments if provided
    if comments:
        # Update the request_data with comments (if using JSON field)
        import json

        try:
            request_data_dict = json.loads(request.request_data) if request.request_data else {}
        except (json.JSONDecodeError, TypeError):
            request_data_dict = {}

        request_data_dict["approval_comments"] = comments
        request_data_dict["approved_by"] = str(current_user.id)
        request.request_data = json.dumps(request_data_dict)
        await session.commit()

    # Process the approval using the appropriate service function
    try:
        # ROUTE TO SERVICE FUNCTION BASED ON TYPE - focusing on comp-off only
        if entity_type in ["compoff", "compoff_credit"]:
            from src.services.compoff_service import (
                handle_approval_status_change as handle_compoff_credit,
            )

            await handle_compoff_credit(session, approval_id, new_status, current_user.id)

        elif entity_type in ["leave", "compoff_avail"]:
            from src.services.compoff_service import (
                handle_approval_status_change as handle_avail_compoff,
            )

            await handle_avail_compoff(session, approval_id, new_status, current_user.id)

        elif entity_type == "regularization":
            from src.services.regularization_service import (
                handle_approval_status_change as handle_regularization,
            )

            await handle_regularization(session, approval_id, new_status, current_user.id)

        elif entity_type == "regularization_revocation":
            from src.services.regularization_service import (
                handle_approval_status_change as handle_regularization_rev,
            )

            await handle_regularization_rev(session, approval_id, new_status, current_user.id, comments, is_revocation=True)

        elif entity_type == "hr_override":
            from src.services.hr_punch_override_service import HrPunchOverrideService

            override_service = HrPunchOverrideService(session)
            await override_service.handle_approval_status_change(
                approval_request_id=approval_id,
                new_status=new_status,
                approver_id=current_user.id,
                decision_reason=comments or "Approved via approval modal",
            )

        else:
            # For other entity types, just update status for now
            request.status = new_status
            request.updated_at = datetime.utcnow()

            if new_status == ApprovalStatus.APPROVED:
                request.completed_at = datetime.utcnow()

            await session.commit()

        print(f"Successfully processed approval request {approval_id} to {status}")

    except Exception as e:
        # Log the detailed error
        import traceback

        print(f"Error in approval processing: {str(e)}")
        print(f"Traceback: {traceback.format_exc()}")
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to process approval: {str(e)}")

    return {"approval_id": approval_id, "action": action, "status": status, "comments": comments}
