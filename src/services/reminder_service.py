"""
Service for managing reminders for pending approvals and other workflow tasks.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.approval import ApprovalRequest, ApprovalStatus, ApprovalWorkflowStep
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role
from src.services.email_service import EmailService

logger = logging.getLogger(__name__)


class ReminderService:
    """Service for sending reminders about pending actions"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.email_service = EmailService()

    async def send_approval_reminders(self, hours_threshold: int = 120) -> Dict[str, Any]:
        """
        Find pending approval requests and send reminders to the current approvers.
        
        Args:
            hours_threshold: Only remind about requests older than this many hours. (Default: 120h = 5 days)
            
        Returns:
            Dict with statistics about reminders sent.
        """
        logger.info(f"Starting approval reminders job (threshold: {hours_threshold} hours)")
        
        threshold_time = datetime.utcnow() - timedelta(hours=hours_threshold)
        
        # Query for pending requests older than threshold
        query = (
            select(ApprovalRequest, Employee, ApprovalWorkflowStep, Role)
            .join(Employee, ApprovalRequest.requester_id == Employee.id)
            .join(
                ApprovalWorkflowStep,
                (ApprovalWorkflowStep.workflow_id == ApprovalRequest.workflow_id)
                & (ApprovalWorkflowStep.step_order == ApprovalRequest.current_step),
            )
            .join(Role, ApprovalWorkflowStep.approver_role_id == Role.id)
            .where(
                and_(
                    ApprovalRequest.status == ApprovalStatus.PENDING,
                    ApprovalRequest.created_at <= threshold_time
                )
            )
        )
        
        result = await self.db.execute(query)
        pending_data = result.all()
        
        reminders_sent = 0
        approvers_contacted = set()
        errors = 0
        
        # Group requests by approver
        approver_requests: Dict[UUID, List[ApprovalRequest]] = {}
        approver_employees: Dict[UUID, Employee] = {}
        
        for req, requester, workflow_step, approver_role in pending_data:
            # Find employees who have this approver role
            approver_query = (
                select(Employee)
                .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
                .where(
                    and_(
                        EmployeeRole.role_id == approver_role.id,
                        EmployeeRole.is_active == True
                    )
                )
            )
            approver_result = await self.db.execute(approver_query)
            approvers = approver_result.scalars().all()
            
            for approver in approvers:
                if approver.id not in approver_requests:
                    approver_requests[approver.id] = []
                    approver_employees[approver.id] = approver
                approver_requests[approver.id].append(req)
        
        # Send one email per approver with their total pending count
        for approver_id, requests in approver_requests.items():
            approver = approver_employees[approver_id]
            pending_count = len(requests)
            
            try:
                # Send email using the standard EmailService
                # We need to use send_workflow_email style or direct send_email
                # Since we added a template, we can use the TemplateService logic
                
                # Mock a simplified version of send_workflow_email call logic
                template_data = {
                    "manager_name": f"{approver.first_name} {approver.last_name}",
                    "pending_count": pending_count,
                    "portal_link": "https://oneinspira.inspiraenterprise.com/approvals/inbox"
                }
                
                success = await self.email_service.send_workflow_email(
                    template_name="approval_reminder",
                    to_employee=approver,
                    template_data=template_data
                )
                
                if success:
                    reminders_sent += 1
                    approvers_contacted.add(approver.id)
                    logger.info(f"Sent approval reminder to {approver.email} for {pending_count} requests")
                else:
                    errors += 1
                    logger.error(f"Failed to send approval reminder to {approver.email}")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Error processing reminder for {approver.email}: {e}")
                
        return {
            "total_pending_requests_processed": len(pending_data),
            "reminders_sent_emails": reminders_sent,
            "unique_approvers_contacted": len(approvers_contacted),
            "errors": errors
        }

    async def send_missing_punch_notifications(self) -> Dict[str, Any]:
        """
        Find employees who were scheduled for a shift yesterday but have no punch records.
        Sends an email reminder to each such employee.
        """
        from src.models.roster import RosterEntry
        from src.models.punch import PunchRecord
        from src.models.shift import Shift
        from sqlalchemy import exists, outerjoin
        
        yesterday = (datetime.utcnow() - timedelta(days=1)).date()
        logger.info(f"Starting missing punch notifications job for date: {yesterday}")
        
        # Subquery to check for existing punches
        punch_exists = exists().where(
            and_(
                PunchRecord.employee_id == RosterEntry.employee_id,
                PunchRecord.date == yesterday
            )
        )
        
        # Query for RosterEntries on working days with no punch record
        query = (
            select(RosterEntry, Employee, Shift)
            .join(Employee, RosterEntry.employee_id == Employee.id)
            .join(Shift, RosterEntry.shift_id == Shift.id)
            .where(
                and_(
                    RosterEntry.roster_date == yesterday,
                    RosterEntry.is_week_off == False,
                    RosterEntry.is_holiday == False,
                    RosterEntry.shift_id != None,
                    ~punch_exists
                )
            )
        )
        
        result = await self.db.execute(query)
        missing_punches = result.all()
        
        notifications_sent = 0
        errors = 0
        
        for roster_entry, employee, shift in missing_punches:
            try:
                # Prepare template data
                template_data = {
                    "date": yesterday.strftime("%B %d, %Y"),
                    "shift_name": shift.name,
                    "shift_time": f"{shift.start_time.strftime('%H:%M')} - {shift.calculated_end_time.strftime('%H:%M')}",
                }
                
                success = await self.email_service.send_workflow_email(
                    template_name="missing_punch_notification",
                    to_employee=employee,
                    template_data=template_data
                )
                
                if success:
                    notifications_sent += 1
                    logger.info(f"Sent missing punch alert to {employee.email} for {yesterday}")
                else:
                    errors += 1
                    logger.error(f"Failed to send missing punch alert to {employee.email}")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Error sending missing punch alert to {employee.email}: {e}")
                
        return {
            "date_processed": str(yesterday),
            "total_missing_punches_found": len(missing_punches),
            "notifications_sent": notifications_sent,
            "errors": errors
        }

    async def send_missing_punch_notifications(self) -> Dict[str, Any]:
        """
        Find employees who were scheduled for a shift yesterday but have no punch records.
        Sends an email reminder to each such employee.
        """
        from src.models.roster import RosterEntry
        from src.models.punch import PunchRecord
        from src.models.shift import Shift
        from sqlalchemy import exists, outerjoin
        
        yesterday = (datetime.utcnow() - timedelta(days=1)).date()
        logger.info(f"Starting missing punch notifications job for date: {yesterday}")
        
        # Subquery to check for existing punches
        punch_exists = exists().where(
            and_(
                PunchRecord.employee_id == RosterEntry.employee_id,
                PunchRecord.date == yesterday
            )
        )
        
        # Query for RosterEntries on working days with no punch record
        query = (
            select(RosterEntry, Employee, Shift)
            .join(Employee, RosterEntry.employee_id == Employee.id)
            .join(Shift, RosterEntry.shift_id == Shift.id)
            .where(
                and_(
                    RosterEntry.roster_date == yesterday,
                    RosterEntry.is_week_off == False,
                    RosterEntry.is_holiday == False,
                    RosterEntry.shift_id != None,
                    ~punch_exists
                )
            )
        )
        
        result = await self.db.execute(query)
        missing_punches = result.all()
        
        notifications_sent = 0
        errors = 0
        
        for roster_entry, employee, shift in missing_punches:
            try:
                # Prepare template data
                template_data = {
                    "date": yesterday.strftime("%B %d, %Y"),
                    "shift_name": shift.name,
                    "shift_time": f"{shift.start_time.strftime('%H:%M')} - {shift.calculated_end_time.strftime('%H:%M')}",
                }
                
                success = await self.email_service.send_workflow_email(
                    template_name="missing_punch_notification",
                    to_employee=employee,
                    template_data=template_data
                )
                
                if success:
                    notifications_sent += 1
                    logger.info(f"Sent missing punch alert to {employee.email} for {yesterday}")
                else:
                    errors += 1
                    logger.error(f"Failed to send missing punch alert to {employee.email}")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Error sending missing punch alert to {employee.email}: {e}")
                
        return {
            "date_processed": str(yesterday),
            "total_missing_punches_found": len(missing_punches),
            "notifications_sent": notifications_sent,
            "errors": errors
        }

    async def send_late_punch_reminders(self, grace_minutes: int = 60) -> Dict[str, Any]:
        """
        Find employees whose shift started more than grace_minutes ago but haven't punched in yet.
        """
        from src.models.roster import RosterEntry
        from src.models.punch import PunchRecord
        from src.models.shift import Shift
        from sqlalchemy import exists, cast, Time
        
        now = datetime.utcnow()
        today = now.date()
        current_time_str = now.strftime("%H:%M")
        
        logger.info(f"Starting late punch reminders job for {today} at {current_time_str}")
        
        # We look for shifts that started between (now - 90 mins) and (now - 60 mins)
        # to ensure we catch them in our 30-minute interval run without missing or double-sending too much.
        # Alternatively, we could track 'reminder_sent' in a cache, but time-window is simpler for now.
        upper_bound = (now - timedelta(minutes=grace_minutes)).time()
        lower_bound = (now - timedelta(minutes=grace_minutes + 31)).time()
        
        # Subquery to check for existing punches today
        punch_exists = exists().where(
            and_(
                PunchRecord.employee_id == RosterEntry.employee_id,
                PunchRecord.date == today
            )
        )
        
        # Query for RosterEntries today with no punch record and shift started > 60m ago
        query = (
            select(RosterEntry, Employee, Shift)
            .join(Employee, RosterEntry.employee_id == Employee.id)
            .join(Shift, RosterEntry.shift_id == Shift.id)
            .where(
                and_(
                    RosterEntry.roster_date == today,
                    RosterEntry.is_week_off == False,
                    RosterEntry.is_holiday == False,
                    Shift.start_time <= upper_bound,
                    Shift.start_time > lower_bound,
                    ~punch_exists
                )
            )
        )
        
        result = await self.db.execute(query)
        late_punches = result.all()
        
        notifications_sent = 0
        errors = 0
        
        for roster_entry, employee, shift in late_punches:
            try:
                # Prepare template data
                template_data = {
                    "date": today.strftime("%B %d, %Y"),
                    "shift_name": shift.name,
                    "shift_start_time": shift.start_time.strftime('%H:%M'),
                    "current_time": now.strftime('%I:%M %p') + " UTC"
                }
                
                success = await self.email_service.send_workflow_email(
                    template_name="late_punch_reminder",
                    to_employee=employee,
                    template_data=template_data
                )
                
                if success:
                    notifications_sent += 1
                    logger.info(f"Sent late punch reminder to {employee.email}")
                else:
                    errors += 1
                    logger.error(f"Failed to send late punch reminder to {employee.email}")
                    
            except Exception as e:
                errors += 1
                logger.error(f"Error sending late punch reminder to {employee.email}: {e}")
                
        return {
            "date_processed": str(today),
            "total_late_punches_found": len(late_punches),
            "notifications_sent": notifications_sent,
            "errors": errors
        }

async def run_approval_reminders(db: AsyncSession, hours_threshold: int = 24):
    """Wrapper function for the scheduler"""
    service = ReminderService(db)
    return await service.send_approval_reminders(hours_threshold)

async def run_missing_punch_notifications(db: AsyncSession):
    """Wrapper function for the scheduler"""
    service = ReminderService(db)
    return await service.send_missing_punch_notifications()

async def run_late_punch_reminders(db: AsyncSession):
    """Wrapper function for the scheduler"""
    service = ReminderService(db)
    return await service.send_late_punch_reminders()
