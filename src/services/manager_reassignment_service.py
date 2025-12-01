"""
Service for handling automatic reassignment of pending transactions when manager changes.

This service ensures that when an employee's reporting manager changes (e.g., due to
Oracle sync or manual updates), all their pending approval requests are automatically
reassigned to the new manager.
"""

from datetime import datetime
from typing import Dict, List
from uuid import UUID

from sqlalchemy import and_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.compoff import CompoffAvailRequest, CompoffCreditRequest
from src.models.employee import Employee
from src.models.leave import LeaveApplication, LeaveStatus
from src.models.notification import Notification, NotificationType
from src.models.regularization import RegularizationRequest, RegularizationStatus


class ManagerReassignmentService:
    """Service for auto-reassigning pending transactions when manager changes"""

    @staticmethod
    async def reassign_pending_transactions(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID | None,
    ) -> Dict[str, int]:
        """
        Reassign all pending transactions from old manager to new manager.

        If new_manager_id is None (manager exited without replacement),
        automatically escalates to manager_l2_id as fallback.

        Args:
            session: Database session
            employee_id: Employee whose manager changed
            old_manager_id: Previous manager ID (can be None if first assignment)
            new_manager_id: New manager ID (can be None if manager removed)

        Returns:
            Dictionary with counts of reassigned transactions by type
        """
        if old_manager_id == new_manager_id:
            # No change in manager
            return {
                "regularization": 0,
                "compoff_credit": 0,
                "compoff_avail": 0,
                "leave": 0,
                "notifications": 0,
                "approvals": 0,
                "fallback_used": False,
            }

        counts = {
            "regularization": 0,
            "compoff_credit": 0,
            "compoff_avail": 0,
            "leave": 0,
            "notifications": 0,
            "approvals": 0,
            "fallback_used": False,
        }

        # L2 Manager Fallback: If L1 manager is null (exited), try L2 manager
        if not new_manager_id:
            # Fetch employee's L2 manager
            result = await session.execute(
                select(Employee.manager_l2_id).where(Employee.id == employee_id)
            )
            manager_l2_data = result.scalar_one_or_none()

            if manager_l2_data:
                new_manager_id = manager_l2_data
                counts["fallback_used"] = True
                # Note: This will be logged by the caller

        # Only proceed if there's a manager to assign to (L1 or L2)
        if new_manager_id:
            # 1. Reassign regularization requests
            counts["regularization"] = await ManagerReassignmentService._reassign_regularization_requests(
                session, employee_id, old_manager_id, new_manager_id
            )

            # 2. Reassign comp-off credit requests
            counts["compoff_credit"] = await ManagerReassignmentService._reassign_compoff_credit_requests(
                session, employee_id, old_manager_id, new_manager_id
            )

            # 3. Reassign comp-off avail requests
            counts["compoff_avail"] = await ManagerReassignmentService._reassign_compoff_avail_requests(
                session, employee_id, old_manager_id, new_manager_id
            )

            # 4. Reassign leave applications
            counts["leave"] = await ManagerReassignmentService._reassign_leave_applications(
                session, employee_id, old_manager_id, new_manager_id
            )

            # 5. Update pending notifications
            counts["notifications"] = await ManagerReassignmentService._reassign_notifications(
                session, employee_id, old_manager_id, new_manager_id
            )

            # 6. Update approval requests
            counts["approvals"] = await ManagerReassignmentService._reassign_approval_requests(
                session, employee_id, old_manager_id, new_manager_id
            )

            await session.commit()

        return counts

    @staticmethod
    async def _reassign_regularization_requests(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID,
    ) -> int:
        """Reassign pending regularization requests to new manager"""
        stmt = (
            update(RegularizationRequest)
            .where(
                and_(
                    RegularizationRequest.employee_id == employee_id,
                    RegularizationRequest.status == RegularizationStatus.PENDING,
                )
            )
            .values(
                approver_id=new_manager_id,
                updated_at=datetime.utcnow(),
            )
        )

        # If old_manager_id exists, also filter by it for safety
        if old_manager_id:
            stmt = stmt.where(RegularizationRequest.approver_id == old_manager_id)

        result = await session.execute(stmt)
        return result.rowcount

    @staticmethod
    async def _reassign_compoff_credit_requests(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID,
    ) -> int:
        """Reassign pending comp-off credit requests to new manager"""
        stmt = (
            update(CompoffCreditRequest)
            .where(
                and_(
                    CompoffCreditRequest.employee_id == employee_id,
                    CompoffCreditRequest.status == "PENDING",
                )
            )
            .values(
                approver_id=new_manager_id,
                updated_at=datetime.utcnow(),
            )
        )

        if old_manager_id:
            stmt = stmt.where(CompoffCreditRequest.approver_id == old_manager_id)

        result = await session.execute(stmt)
        return result.rowcount

    @staticmethod
    async def _reassign_compoff_avail_requests(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID,
    ) -> int:
        """Reassign pending comp-off avail/redemption requests to new manager"""
        stmt = (
            update(CompoffAvailRequest)
            .where(
                and_(
                    CompoffAvailRequest.employee_id == employee_id,
                    CompoffAvailRequest.status == "PENDING",
                )
            )
            .values(
                approver_id=new_manager_id,
                updated_at=datetime.utcnow(),
            )
        )

        if old_manager_id:
            stmt = stmt.where(CompoffAvailRequest.approver_id == old_manager_id)

        result = await session.execute(stmt)
        return result.rowcount

    @staticmethod
    async def _reassign_leave_applications(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID,
    ) -> int:
        """
        Reassign pending leave applications to new manager.

        Note: LeaveApplication doesn't have a direct approver_id field.
        It relies on employee.manager_l1_id lookup, so we only need to update
        if reviewed_by_id was set to the old manager but status is still pending.
        """
        stmt = (
            update(LeaveApplication)
            .where(
                and_(
                    LeaveApplication.employee_id == employee_id,
                    LeaveApplication.status == LeaveStatus.PENDING,
                    LeaveApplication.reviewed_by_id.is_(None),  # Not yet reviewed
                )
            )
            .values(updated_at=datetime.utcnow())
        )

        # Note: Since LeaveApplication approval uses employee.manager_l1_id dynamically,
        # we don't need to update reviewed_by_id. The system will automatically
        # use the new manager when they review.

        result = await session.execute(stmt)
        return result.rowcount

    @staticmethod
    async def _reassign_notifications(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID,
    ) -> int:
        """Reassign unread ACTION notifications to new manager"""
        if not old_manager_id:
            # Can't reassign notifications if we don't know the old manager
            return 0

        # Find all pending approval-related notifications for this employee
        # that were sent to the old manager
        stmt = (
            update(Notification)
            .where(
                and_(
                    Notification.recipient_id == old_manager_id,
                    Notification.notification_type == NotificationType.ACTION,
                    Notification.is_read == False,
                    # Reference types related to employee approvals
                    Notification.reference_type.in_([
                        "regularization_request",
                        "compoff_credit_request",
                        "compoff_avail_request",
                        "leave_application",
                    ]),
                )
            )
            .values(
                recipient_id=new_manager_id,
                updated_at=datetime.utcnow(),
            )
        )

        result = await session.execute(stmt)
        return result.rowcount

    @staticmethod
    async def _reassign_approval_requests(
        session: AsyncSession,
        employee_id: UUID,
        old_manager_id: UUID | None,
        new_manager_id: UUID,
    ) -> int:
        """Reassign pending approval workflow requests to new manager"""
        if not old_manager_id:
            return 0

        stmt = (
            update(ApprovalRequest)
            .where(
                and_(
                    ApprovalRequest.current_approver_id == old_manager_id,
                    ApprovalRequest.status == ApprovalStatus.PENDING,
                )
            )
            .values(
                current_approver_id=new_manager_id,
                updated_at=datetime.utcnow(),
            )
        )

        result = await session.execute(stmt)
        return result.rowcount

    @staticmethod
    async def handle_bulk_manager_changes(
        session: AsyncSession,
        employee_manager_changes: List[Dict[str, UUID | None]],
    ) -> Dict[str, Dict[str, int]]:
        """
        Handle multiple manager changes in bulk (e.g., from Oracle sync).

        Args:
            session: Database session
            employee_manager_changes: List of dicts with keys:
                - employee_id: UUID
                - old_manager_id: UUID | None
                - new_manager_id: UUID | None

        Returns:
            Dictionary mapping employee_id to reassignment counts
        """
        results = {}

        for change in employee_manager_changes:
            employee_id = change["employee_id"]
            old_manager_id = change.get("old_manager_id")
            new_manager_id = change.get("new_manager_id")

            counts = await ManagerReassignmentService.reassign_pending_transactions(
                session=session,
                employee_id=employee_id,
                old_manager_id=old_manager_id,
                new_manager_id=new_manager_id,
            )

            if sum(counts.values()) > 0:
                results[str(employee_id)] = counts

        return results

    @staticmethod
    async def get_pending_transaction_counts(
        session: AsyncSession,
        employee_id: UUID,
        manager_id: UUID,
    ) -> Dict[str, int]:
        """
        Get count of pending transactions for an employee that are assigned to a specific manager.

        Useful for reporting/auditing before reassignment.
        """
        counts = {}

        # Count regularization requests
        reg_count = await session.scalar(
            select(RegularizationRequest)
            .where(
                and_(
                    RegularizationRequest.employee_id == employee_id,
                    RegularizationRequest.approver_id == manager_id,
                    RegularizationRequest.status == RegularizationStatus.PENDING,
                )
            )
            .count()
        )
        counts["regularization"] = reg_count or 0

        # Count comp-off credit requests
        credit_count = await session.scalar(
            select(CompoffCreditRequest)
            .where(
                and_(
                    CompoffCreditRequest.employee_id == employee_id,
                    CompoffCreditRequest.approver_id == manager_id,
                    CompoffCreditRequest.status == "PENDING",
                )
            )
            .count()
        )
        counts["compoff_credit"] = credit_count or 0

        # Count comp-off avail requests
        avail_count = await session.scalar(
            select(CompoffAvailRequest)
            .where(
                and_(
                    CompoffAvailRequest.employee_id == employee_id,
                    CompoffAvailRequest.approver_id == manager_id,
                    CompoffAvailRequest.status == "PENDING",
                )
            )
            .count()
        )
        counts["compoff_avail"] = avail_count or 0

        # Count leave applications (pending and not yet reviewed)
        leave_count = await session.scalar(
            select(LeaveApplication)
            .where(
                and_(
                    LeaveApplication.employee_id == employee_id,
                    LeaveApplication.status == LeaveStatus.PENDING,
                    LeaveApplication.reviewed_by_id.is_(None),
                )
            )
            .count()
        )
        counts["leave"] = leave_count or 0

        return counts
