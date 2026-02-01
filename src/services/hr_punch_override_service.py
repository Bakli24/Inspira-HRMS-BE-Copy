"""
HR Punch Override Service

Handles HR-initiated punch time override requests that require manager approval.
Stores override data in approval_request.request_data as JSON (no new tables).
"""

import json
from datetime import date, datetime, time
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.employee import Employee
from src.models.punch import PunchRecord
from src.models.regularization import RegularizationRequest, RegularizationReason, RegularizationStatus
from src.services.audit_service import AuditService
from src.services.compoff_service import create_async_notification, mark_approval_notifications_actioned
from src.services.workflow_email_service import WorkflowEmailService
from src.services.attendance_processing_service import AttendanceProcessingService
from src.utils.validators import CommonValidators as validate


class HrOverrideError(Exception):
    """Custom exception for HR override errors"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class HrPunchOverrideService:
    """Service for handling HR punch override requests with manager approval"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.client_timezone = "Asia/Kolkata"

    async def submit_override_request(
        self,
        employee_id: UUID,
        hr_user_id: UUID,
        target_date: date,
        proposed_punch_in: Optional[time],
        proposed_punch_out: Optional[time],
        override_reason: str,
        client_timezone: str = "Asia/Kolkata",
        reason_code: Optional[RegularizationReason] = None,
    ) -> dict:
        """
        Submit HR punch override request for manager approval.

        Args:
            employee_id: Target employee UUID
            hr_user_id: HR user who is submitting the override
            target_date: Date for which punch times should be overridden
            proposed_punch_in: Proposed punch in time
            proposed_punch_out: Proposed punch out time
            override_reason: Reason for the override
            client_timezone: Client timezone

        Returns:
            dict containing approval_request and metadata

        Raises:
            HrOverrideError: If validation fails
        """
        self.client_timezone = client_timezone

        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        hr_user_id = validate.validate_uuid(hr_user_id, "HR User ID")
        validate.validate_required_field(override_reason, "Override Reason")
        validate.validate_string_length(override_reason, max_length=500, field_name="Override Reason")

        print(f"🔍 HR_OVERRIDE: Starting override request for employee {employee_id}")
        print(f"🔍 HR_OVERRIDE: Date: {target_date}, HR User: {hr_user_id}")

        # Get employee with manager info
        employee_result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.manager_l1))
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise HrOverrideError("ERR_EMPLOYEE_NOT_FOUND", f"Employee {employee_id} not found")

        # Get HR user details
        hr_user_result = await self.db.execute(
            select(Employee).where(Employee.id == hr_user_id)
        )
        hr_user = hr_user_result.scalar_one_or_none()

        if not hr_user:
            raise HrOverrideError("ERR_HR_USER_NOT_FOUND", f"HR user {hr_user_id} not found")

        # Validate HR user has HR role
        if not hr_user.is_hr:
            raise HrOverrideError("ERR_UNAUTHORIZED", "Only HR users can submit override requests")

        # Check if employee has a manager
        if not employee.manager_l1_id:
            raise HrOverrideError(
                "ERR_NO_MANAGER",
                f"No manager found for employee {employee.employee_id}. Cannot route approval request.",
            )

        print(f"🔍 HR_OVERRIDE: Manager found: {employee.manager_l1_id}")

        # Prepare request data as JSON
        request_data = {
            "type": "hr_override",
            "employee_id": str(employee_id),
            "hr_user_id": str(hr_user_id),
            "target_date": target_date.isoformat(),
            "proposed_punch_in": proposed_punch_in.isoformat() if proposed_punch_in else None,
            "proposed_punch_out": proposed_punch_out.isoformat() if proposed_punch_out else None,
            "override_reason": override_reason,
            "reason_code": reason_code.value if hasattr(reason_code, "value") else str(reason_code) if reason_code else None,
            "employee_code": employee.employee_id,
            "employee_name": f"{employee.first_name} {employee.last_name}",
            "hr_user_name": f"{hr_user.first_name} {hr_user.last_name}",
        }

        # Create approval request
        print("🔍 HR_OVERRIDE: Creating approval request...")
        approval_request = ApprovalRequest(
            workflow_id=1,  # Reusing existing workflow ID
            requester_id=hr_user_id,
            entity_type="hr_override",
            entity_id=abs(hash(str(employee_id) + str(target_date))) % 2147483647,
            status=ApprovalStatus.PENDING,
            request_data=json.dumps(request_data),
        )
        self.db.add(approval_request)
        await self.db.flush()
        print(f"🔍 HR_OVERRIDE: Approval request created, ID: {approval_request.id}")

        # Create RegularizationRequest for Explorer visibility
        # Calculate payroll cycle (year and month) from target_date
        payroll_year = target_date.year
        payroll_month = target_date.month
        
        print("🔍 HR_OVERRIDE: Creating RegularizationRequest for Explorer visibility...")
        regularization_request = RegularizationRequest(
            employee_id=employee_id,
            approver_id=employee.manager_l1_id,
            regularization_date=target_date,
            reason_code=reason_code or RegularizationReason.FORGOT_TO_PUNCH_IN,
            employee_comment=f"[HR Override] {override_reason}",
            proposed_punch_in=proposed_punch_in,
            proposed_punch_out=proposed_punch_out,
            status=RegularizationStatus.PENDING,
            approval_request_id=approval_request.id,
            payroll_cycle_year=payroll_year,
            payroll_cycle_month=payroll_month,
            submitted_at=datetime.utcnow(),
        )
        self.db.add(regularization_request)
        await self.db.flush()
        print(f"🔍 HR_OVERRIDE: RegularizationRequest created, ID: {regularization_request.id}")

        # Send notifications
        print("🔍 HR_OVERRIDE: Sending notifications...")
        await self._send_submission_notifications(
            approval_request=approval_request,
            employee=employee,
            hr_user=hr_user,
            manager=employee.manager_l1,
            request_data=request_data,
        )

        await self.db.flush()
        print("🔍 HR_OVERRIDE: Override request submitted successfully!")

        return {
            "approval_request_id": approval_request.id,
            "status": approval_request.status.value,
            "employee_code": employee.employee_id,
            "employee_name": f"{employee.first_name} {employee.last_name}",
            "approver_id": employee.manager_l1_id,
            "approver_name": f"{employee.manager_l1.first_name} {employee.manager_l1.last_name}" if employee.manager_l1 else None,
            "target_date": target_date.isoformat(),
        }

    async def apply_direct_override(
        self,
        employee_id: UUID,
        hr_user_id: UUID,
        target_date: date,
        proposed_punch_in: Optional[time],
        proposed_punch_out: Optional[time],
        override_reason: str,
        client_timezone: str = "Asia/Kolkata",
        reason_code: Optional[RegularizationReason] = None,
    ) -> dict:
        """
        Apply direct punch override (Regularization) by HR without manager approval.
        
        Args:
            employee_id: Target employee UUID
            hr_user_id: HR user who is performing the override
            target_date: Date for which punch times should be overridden
            proposed_punch_in: New punch in time
            proposed_punch_out: New punch out time
            override_reason: Reason for the override
            client_timezone: Client timezone

        Returns:
            dict containing operation details
        """
        self.client_timezone = client_timezone

        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        hr_user_id = validate.validate_uuid(hr_user_id, "HR User ID")
        validate.validate_required_field(override_reason, "Override Reason")
        validate.validate_string_length(override_reason, max_length=500, field_name="Override Reason")

        print(f"🔍 HR_DIRECT_OVERRIDE: Starting direct override for employee {employee_id}")

        # Get employee details
        employee_result = await self.db.execute(
            select(Employee)
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise HrOverrideError("ERR_EMPLOYEE_NOT_FOUND", f"Employee {employee_id} not found")

        # Get HR user details
        hr_user_result = await self.db.execute(
            select(Employee).where(Employee.id == hr_user_id)
        )
        hr_user = hr_user_result.scalar_one_or_none()

        if not hr_user:
            raise HrOverrideError("ERR_HR_USER_NOT_FOUND", f"HR user {hr_user_id} not found")

        # Validate HR user has HR role
        if not hr_user.is_hr:
            raise HrOverrideError("ERR_UNAUTHORIZED", "Only HR users can perform direct overrides")

        # Create/Update punch record immediately
        print(f"🔍 HR_DIRECT_OVERRIDE: Updating punch record for {target_date}")
        
        punch_record = await self._create_or_update_punch_record(
            employee_id=employee_id,
            target_date=target_date,
            punch_in=proposed_punch_in,
            punch_out=proposed_punch_out,
            override_reason=override_reason,
            hr_user_name=f"{hr_user.first_name} {hr_user.last_name}",
            manager_name="HR Direct Action", # No manager involved
            client_timezone=client_timezone,
            reason_code=reason_code,
        )

        # Create a "Shadow" Approval Request for audit/history purposes
        # We mark it as APPROVED immediately
        request_data = {
            "type": "hr_direct_override",
            "employee_id": str(employee_id),
            "hr_user_id": str(hr_user_id),
            "target_date": target_date.isoformat(),
            "proposed_punch_in": proposed_punch_in.isoformat() if proposed_punch_in else None,
            "proposed_punch_out": proposed_punch_out.isoformat() if proposed_punch_out else None,
            "override_reason": override_reason,
            "reason_code": reason_code.value if hasattr(reason_code, "value") else str(reason_code) if reason_code else None,
            "decision_reason": "Direct Regularization by HR",
            "approved_at": datetime.utcnow().isoformat(),
            "punch_record_id": str(punch_record.punch_id),
        }

        approval_request = ApprovalRequest(
            workflow_id=1,
            requester_id=hr_user_id,
            entity_type="hr_direct_override",
            entity_id=abs(hash(str(employee_id) + str(target_date) + "DIRECT")) % 2147483647,
            status=ApprovalStatus.APPROVED,
            request_data=json.dumps(request_data),
            completed_at=datetime.utcnow(),
        )
        self.db.add(approval_request)
        
        # Send notification to Employee only
        await create_async_notification(
            session=self.db,
            recipient_id=employee.id,
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            title="Attendance Regularized by HR",
            message=f"HR has updated your attendance for {target_date}. Reason: {override_reason}",
            reference_type="hr_override",
        )

        await self.db.commit()
        
        # Trigger attendance processing to update summary records
        try:
            processing_service = AttendanceProcessingService(self.db)
            await processing_service.process_daily_attendance(
                employee_id=employee_id,
                attendance_date=target_date
            )
            await self.db.commit()
        except Exception:
            # Don't fail the whole operation if summary update fails
            pass

        return {
            "status": "SUCCESS",
            "message": "Attendance regularized successfully",
            "employee_name": f"{employee.first_name} {employee.last_name}",
            "employee_code": employee.employee_id,
            "date": target_date.isoformat(),
            "punch_record_id": str(punch_record.punch_id),
            "approval_request_id": approval_request.id
        }

    async def approve_override_request(
        self,
        approval_request_id: int,
        approver_id: UUID,
        decision_reason: str,
        client_timezone: str = "Asia/Kolkata",
    ) -> dict:
        """
        Manager approves the HR override request.
        Updates punch records with the proposed times.

        Args:
            approval_request_id: ApprovalRequest ID
            approver_id: Manager UUID
            decision_reason: Manager's approval reason
            client_timezone: Client timezone

        Returns:
            dict containing approval details

        Raises:
            HrOverrideError: If validation or approval fails
        """
        self.client_timezone = client_timezone

        # Validate inputs
        approver_id = validate.validate_uuid(approver_id, "Approver ID")
        validate.validate_required_field(decision_reason, "Decision Reason")

        print(f"🔍 HR_OVERRIDE_APPROVE: Approving request {approval_request_id}")

        # Get approval request
        result = await self.db.execute(
            select(ApprovalRequest).where(ApprovalRequest.id == approval_request_id)
        )
        approval_request = result.scalar_one_or_none()

        if not approval_request:
            raise HrOverrideError(
                "ERR_REQUEST_NOT_FOUND",
                f"Approval request {approval_request_id} not found"
            )

        if approval_request.status != ApprovalStatus.PENDING:
            raise HrOverrideError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {approval_request_id} is already {approval_request.status.value}",
            )

        # Parse request data
        request_data = json.loads(approval_request.request_data)
        employee_id = UUID(request_data["employee_id"])
        hr_user_id = UUID(request_data["hr_user_id"])
        target_date_str = request_data["target_date"]
        target_date = datetime.fromisoformat(target_date_str).date()
        proposed_punch_in_str = request_data.get("proposed_punch_in")
        proposed_punch_out_str = request_data.get("proposed_punch_out")
        override_reason = request_data["override_reason"]

        # Convert time strings back to time objects
        proposed_punch_in = time.fromisoformat(proposed_punch_in_str) if proposed_punch_in_str else None
        proposed_punch_out = time.fromisoformat(proposed_punch_out_str) if proposed_punch_out_str else None
        reason_code_str = request_data.get("reason_code")
        reason_code = RegularizationReason(reason_code_str) if reason_code_str else None

        # Get employee with manager
        employee_result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.manager_l1))
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise HrOverrideError("ERR_EMPLOYEE_NOT_FOUND", f"Employee {employee_id} not found")

        # Verify approver is the employee's manager
        if employee.manager_l1_id != approver_id:
            raise HrOverrideError(
                "ERR_UNAUTHORIZED_APPROVER",
                f"User {approver_id} is not authorized to approve this request",
            )

        # Prevent self-approval
        if approval_request.requester_id == approver_id:
            raise HrOverrideError(
                "ERR_SELF_APPROVAL",
                "You cannot approve your own request. Please ask another manager or HR to approve.",
            )

        # Get HR user
        hr_user_result = await self.db.execute(
            select(Employee).where(Employee.id == hr_user_id)
        )
        hr_user = hr_user_result.scalar_one_or_none()

        # Get approver (manager)
        manager = employee.manager_l1

        print(f"🔍 HR_OVERRIDE_APPROVE: Creating/updating punch record for {target_date}")

        # Create or update punch record
        punch_record = await self._create_or_update_punch_record(
            employee_id=employee_id,
            target_date=target_date,
            punch_in=proposed_punch_in,
            punch_out=proposed_punch_out,
            override_reason=override_reason,
            hr_user_name=f"{hr_user.first_name} {hr_user.last_name}" if hr_user else "HR",
            manager_name=f"{manager.first_name} {manager.last_name}",
            client_timezone=client_timezone,
            reason_code=reason_code,
        )

        # Update approval request
        approval_request.status = ApprovalStatus.APPROVED
        approval_request.completed_at = datetime.utcnow()
        # Sync notifications: mark any action-required notifications as actioned
        await mark_approval_notifications_actioned(self.db, approval_request.id)

        # Update RegularizationRequest status
        print("🔍 HR_OVERRIDE_APPROVE: Updating RegularizationRequest status...")
        reg_result = await self.db.execute(
            select(RegularizationRequest).where(
                RegularizationRequest.approval_request_id == approval_request.id
            )
        )
        reg_request = reg_result.scalar_one_or_none()
        if reg_request:
            reg_request.status = RegularizationStatus.APPROVED
            reg_request.processed_at = datetime.utcnow()
            reg_request.decision_reason = decision_reason
            reg_request.approved_punch_in = proposed_punch_in
            reg_request.approved_punch_out = proposed_punch_out
            reg_request.punch_record_id = punch_record.punch_id
            print(f"🔍 HR_OVERRIDE_APPROVE: RegularizationRequest {reg_request.id} updated to APPROVED")
        else:
            print("⚠️ HR_OVERRIDE_APPROVE: No RegularizationRequest found for this approval")

        # Add to request_data for history
        request_data["decision_reason"] = decision_reason
        request_data["approved_at"] = datetime.utcnow().isoformat()
        request_data["approver_id"] = str(approver_id)
        request_data["approver_name"] = f"{manager.first_name} {manager.last_name}"
        request_data["punch_record_id"] = str(punch_record.punch_id)
        approval_request.request_data = json.dumps(request_data)

        # Send notifications
        print("🔍 HR_OVERRIDE_APPROVE: Sending approval notifications...")
        await self._send_approval_notifications(
            employee=employee,
            hr_user=hr_user,
            manager=manager,
            request_data=request_data,
            decision_reason=decision_reason,
        )

        await self.db.commit()

        # Trigger attendance processing to update summary records
        # Trigger attendance processing to update summary records
        try:
            processing_service = AttendanceProcessingService(self.db)
            await processing_service.process_daily_attendance(
                employee_id=employee_id,
                attendance_date=target_date
            )
            await self.db.commit()
        except Exception:
            # Don't fail if processing fails
            pass

        return {
            "approval_request_id": approval_request.id,
            "status": "APPROVED",
            "employee_code": employee.employee_id,
            "target_date": target_date.isoformat(),
            "punch_record_id": str(punch_record.punch_id),
            "decision_reason": decision_reason,
        }

    async def reject_override_request(
        self,
        approval_request_id: int,
        approver_id: UUID,
        decision_reason: str,
    ) -> dict:
        """
        Manager rejects the HR override request.

        Args:
            approval_request_id: ApprovalRequest ID
            approver_id: Manager UUID
            decision_reason: Manager's rejection reason

        Returns:
            dict containing rejection details

        Raises:
            HrOverrideError: If validation or rejection fails
        """
        # Validate inputs
        approver_id = validate.validate_uuid(approver_id, "Approver ID")
        validate.validate_required_field(decision_reason, "Decision Reason")

        print(f"🔍 HR_OVERRIDE_REJECT: Rejecting request {approval_request_id}")

        # Get approval request
        result = await self.db.execute(
            select(ApprovalRequest).where(ApprovalRequest.id == approval_request_id)
        )
        approval_request = result.scalar_one_or_none()

        if not approval_request:
            raise HrOverrideError(
                "ERR_REQUEST_NOT_FOUND",
                f"Approval request {approval_request_id} not found"
            )

        if approval_request.status != ApprovalStatus.PENDING:
            raise HrOverrideError(
                "ERR_REQUEST_ALREADY_PROCESSED",
                f"Request {approval_request_id} is already {approval_request.status.value}",
            )

        # Parse request data
        request_data = json.loads(approval_request.request_data)
        employee_id = UUID(request_data["employee_id"])
        hr_user_id = UUID(request_data["hr_user_id"])

        # Get employee with manager
        employee_result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.manager_l1))
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()

        if not employee:
            raise HrOverrideError("ERR_EMPLOYEE_NOT_FOUND", f"Employee {employee_id} not found")

        # Verify approver is the employee's manager
        if employee.manager_l1_id != approver_id:
            raise HrOverrideError(
                "ERR_UNAUTHORIZED_APPROVER",
                f"User {approver_id} is not authorized to reject this request",
            )

        # Prevent self-approval
        if approval_request.requester_id == approver_id:
            raise HrOverrideError(
                "ERR_SELF_APPROVAL",
                "You cannot reject your own request. Please ask another manager or HR to take action.",
            )

        # Get HR user
        hr_user_result = await self.db.execute(
            select(Employee).where(Employee.id == hr_user_id)
        )
        hr_user = hr_user_result.scalar_one_or_none()

        # Get manager
        manager = employee.manager_l1

        # Update approval request
        approval_request.status = ApprovalStatus.REJECTED
        approval_request.completed_at = datetime.utcnow()
        # Sync notifications: mark any action-required notifications as actioned
        await mark_approval_notifications_actioned(self.db, approval_request.id)

        # Update RegularizationRequest status
        print("🔍 HR_OVERRIDE_REJECT: Updating RegularizationRequest status...")
        reg_result = await self.db.execute(
            select(RegularizationRequest).where(
                RegularizationRequest.approval_request_id == approval_request.id
            )
        )
        reg_request = reg_result.scalar_one_or_none()
        if reg_request:
            reg_request.status = RegularizationStatus.REJECTED
            reg_request.processed_at = datetime.utcnow()
            reg_request.decision_reason = decision_reason
            print(f"🔍 HR_OVERRIDE_REJECT: RegularizationRequest {reg_request.id} updated to REJECTED")
        else:
            print("⚠️ HR_OVERRIDE_REJECT: No RegularizationRequest found for this approval")

        # Add to request_data for history
        request_data["decision_reason"] = decision_reason
        request_data["rejected_at"] = datetime.utcnow().isoformat()
        request_data["approver_id"] = str(approver_id)
        request_data["approver_name"] = f"{manager.first_name} {manager.last_name}"
        approval_request.request_data = json.dumps(request_data)

        # Send notifications
        print("🔍 HR_OVERRIDE_REJECT: Sending rejection notifications...")
        await self._send_rejection_notifications(
            employee=employee,
            hr_user=hr_user,
            manager=manager,
            request_data=request_data,
            decision_reason=decision_reason,
        )

        await self.db.commit()
        print("🔍 HR_OVERRIDE_REJECT: Override request rejected!")

        return {
            "approval_request_id": approval_request.id,
            "status": "REJECTED",
            "employee_code": employee.employee_id,
            "decision_reason": decision_reason,
        }

    async def handle_approval_status_change(
        self,
        approval_request_id: int,
        new_status: ApprovalStatus,
        approver_id: UUID,
        decision_reason: str = None,
    ):
        """
        Handle approval status change (called by approval_router).
        Routes to approve or reject based on new_status.

        Args:
            approval_request_id: ApprovalRequest ID
            new_status: New approval status
            approver_id: Manager UUID
            decision_reason: Decision reason (mandatory)
        """
        if not decision_reason:
            raise HrOverrideError("ERR_MISSING_REASON", "Decision reason is required")

        if new_status == ApprovalStatus.APPROVED:
            return await self.approve_override_request(
                approval_request_id=approval_request_id,
                approver_id=approver_id,
                decision_reason=decision_reason,
            )
        elif new_status == ApprovalStatus.REJECTED:
            return await self.reject_override_request(
                approval_request_id=approval_request_id,
                approver_id=approver_id,
                decision_reason=decision_reason,
            )
        else:
            raise HrOverrideError("ERR_INVALID_STATUS", f"Invalid status: {new_status}")

    # Private helper methods

    async def _create_or_update_punch_record(
        self,
        employee_id: UUID,
        target_date: date,
        punch_in: Optional[time],
        punch_out: Optional[time],
        override_reason: str,
        hr_user_name: str,
        manager_name: str,
        client_timezone: str = "Asia/Kolkata",
        reason_code: Optional[RegularizationReason] = None,
    ) -> PunchRecord:
        """Create or update punch record with override times and clean up duplicates"""
        import pytz
        from decimal import Decimal
        from datetime import timedelta
        from sqlalchemy import delete

        # Get timezone object for conversion
        try:
            tz = pytz.timezone(client_timezone)
        except Exception:
            # Fallback to IST if invalid timezone
            tz = pytz.timezone("Asia/Kolkata")

        # Determine if this is a Client Holiday based on reason_code
        reason_val = str(reason_code.value if hasattr(reason_code, 'value') else reason_code)
        is_client_holiday = (reason_val == str(RegularizationReason.CLIENT_HOLIDAY.value))

        # Get existing punch record(s) for the date
        # CONSOLIDATION FIX: Fetch ALL punches to clean up duplicates
        result = await self.db.execute(
            select(PunchRecord)
            .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == target_date))
            .order_by(PunchRecord.created_at.desc())
        )
        punch_records = result.scalars().all()
        
        punch_record = None
        if punch_records:
            punch_record = punch_records[0]
            # If there are multiple records, delete the others to prevent status conflicts
            if len(punch_records) > 1:
                other_ids = [p.punch_id for p in punch_records[1:]]
                await self.db.execute(
                    delete(PunchRecord).where(PunchRecord.punch_id.in_(other_ids))
                )
                print(f"🧹 HR_OVERRIDE: Cleaned up {len(other_ids)} redundant punch records for {target_date}")

        # Convert time to timezone-aware datetime (UTC)
        punch_in_dt = None
        punch_out_dt = None

        if punch_in:
            # Convert to UTC
            punch_in_local = tz.localize(datetime.combine(target_date, punch_in))
            punch_in_dt = punch_in_local.astimezone(pytz.UTC)

        if punch_out:
            # Handle next day punch out for night shifts
            punch_out_date = target_date
            if punch_in and punch_out < punch_in:
                punch_out_date = target_date + timedelta(days=1)

            # Convert to UTC
            punch_out_local = tz.localize(datetime.combine(punch_out_date, punch_out))
            punch_out_dt = punch_out_local.astimezone(pytz.UTC)

        if not punch_record:
            # Create new punch record
            punch_record = PunchRecord(
                employee_id=employee_id,
                date=target_date,
                punch_in=punch_in_dt,
                punch_out=punch_out_dt,
                lat=Decimal("0.0"),
                long=Decimal("0.0"),
                device_type="HR_OVERRIDE",
                device_info=f"HR Override - Approved by {manager_name}",
                location_validation_status="HR_OVERRIDE",
                punch_status="REGULARIZED",
                is_holiday=is_client_holiday,
            )
            self.db.add(punch_record)
            await self.db.flush()  # Get punch_id
            print(f"🔍 HR_OVERRIDE: Created new punch record {punch_record.punch_id}")
        else:
            # Update existing punch record
            punch_record.punch_in = punch_in_dt
            punch_record.punch_out = punch_out_dt
            punch_record.punch_status = "REGULARIZED"
            if is_client_holiday:
                punch_record.is_holiday = True
            punch_record.updated_at = datetime.utcnow()
            print(f"🔍 HR_OVERRIDE: Updated existing punch record {punch_record.punch_id}")

        # Calculate total hours if both times are present
        if punch_record.punch_in and punch_record.punch_out:
            punch_record.calculate_total_hours()

        # Add validation note with override details (matching regularization format)
        override_note = (
            f"Regularized by HR on {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC. "
            f"Approved by Manager {manager_name}. Reason: {override_reason}"
        )

        punch_record.validation_notes = override_note

        # Handle Client Holiday RegularizationRequest linking for reporting logic
        if is_client_holiday:
            # Check if RegularizationRequest already exists for this punch
            reg_query = select(RegularizationRequest).where(
                RegularizationRequest.punch_record_id == punch_record.punch_id
            )
            reg_result = await self.db.execute(reg_query)
            reg_request = reg_result.scalar_one_or_none()
            
            if not reg_request:
                # Create a new approved regularization request
                reg_request = RegularizationRequest(
                    employee_id=employee_id,
                    regularization_date=target_date,
                    reason_code=RegularizationReason.CLIENT_HOLIDAY,
                    status=RegularizationStatus.APPROVED,
                    employee_comment=override_reason,
                    decision_reason=f"Approved by {manager_name} (HR Override Flow)",
                    processed_at=datetime.utcnow(),
                    punch_record_id=punch_record.punch_id,
                    approver_id=None, # System/Automatic in this context
                )
                self.db.add(reg_request)

        await self.db.flush()
        return punch_record

    async def _send_submission_notifications(
        self,
        approval_request: ApprovalRequest,
        employee: Employee,
        hr_user: Employee,
        manager: Employee,
        request_data: dict,
    ):
        """Send notifications when override request is submitted"""
        target_date = request_data["target_date"]
        override_reason = request_data["override_reason"]

        # Notification to Manager (ACTION required)
        await create_async_notification(
            session=self.db,
            recipient_id=manager.id,
            notification_type="ACTION",
            category="ATTENDANCE_REGULARIZATION",
            title="HR Punch Override Requires Approval",
            message=f"HR has requested to override punch times for {employee.first_name} {employee.last_name} on {target_date}",
            action_text="Review Request",
            action_url=f"/approvals/inbox/{approval_request.id}",
            approval_request_id=approval_request.id,
            reference_type="hr_override",
        )

        # Notification to Employee (INFO)
        await create_async_notification(
            session=self.db,
            recipient_id=employee.id,
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            title="Punch Time Override Request",
            message=f"HR has submitted a punch time override request for {target_date}. Awaiting manager approval.",
            reference_type="hr_override",
        )

        # Notification to HR User (INFO)
        await create_async_notification(
            session=self.db,
            recipient_id=hr_user.id,
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            title="Override Request Submitted",
            message=f"Your override request for {employee.first_name} {employee.last_name} on {target_date} has been submitted for manager approval.",
            reference_type="hr_override",
        )

        # Send email to manager
        email_service = WorkflowEmailService(self.db)
        await email_service.send_hr_override_request_submitted(
            approval_request_id=approval_request.id,
            employee=employee,
            hr_user=hr_user,
            manager=manager,
            request_data=request_data,
            client_timezone=self.client_timezone,
        )

    async def _send_approval_notifications(
        self,
        employee: Employee,
        hr_user: Optional[Employee],
        manager: Employee,
        request_data: dict,
        decision_reason: str,
    ):
        """Send notifications when override request is approved"""
        target_date = request_data["target_date"]

        # Notification to Employee (INFO)
        await create_async_notification(
            session=self.db,
            recipient_id=employee.id,
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            title="Punch Time Override Approved",
            message=f"Your manager approved the punch time override for {target_date}",
            reference_type="hr_override",
        )

        # Notification to HR User (INFO)
        if hr_user:
            await create_async_notification(
                session=self.db,
                recipient_id=hr_user.id,
                notification_type="READ",
                category="ATTENDANCE_REGULARIZATION",
                title="Override Request Approved",
                message=f"Manager approved your override request for {employee.first_name} {employee.last_name} on {target_date}",
                reference_type="hr_override",
            )

        # Send email to employee and HR
        email_service = WorkflowEmailService(self.db)
        await email_service.send_hr_override_approved(
            employee=employee,
            hr_user=hr_user,
            manager=manager,
            request_data=request_data,
            decision_reason=decision_reason,
            client_timezone=self.client_timezone,
        )

    async def _send_rejection_notifications(
        self,
        employee: Employee,
        hr_user: Optional[Employee],
        manager: Employee,
        request_data: dict,
        decision_reason: str,
    ):
        """Send notifications when override request is rejected"""
        target_date = request_data["target_date"]

        # Notification to Employee (INFO)
        await create_async_notification(
            session=self.db,
            recipient_id=employee.id,
            notification_type="READ",
            category="ATTENDANCE_REGULARIZATION",
            title="Punch Time Override Rejected",
            message=f"Your manager rejected the punch time override request for {target_date}",
            reference_type="hr_override",
        )

        # Notification to HR User (INFO)
        if hr_user:
            await create_async_notification(
                session=self.db,
                recipient_id=hr_user.id,
                notification_type="READ",
                category="ATTENDANCE_REGULARIZATION",
                title="Override Request Rejected",
                message=f"Manager rejected your override request for {employee.first_name} {employee.last_name} on {target_date}. Reason: {decision_reason}",
                reference_type="hr_override",
            )

        # Send email to HR user
        email_service = WorkflowEmailService(self.db)
        await email_service.send_hr_override_rejected(
            employee=employee,
            hr_user=hr_user,
            manager=manager,
            request_data=request_data,
            decision_reason=decision_reason,
            client_timezone=self.client_timezone,
        )
