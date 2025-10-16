"""Workflow Email Integration Service"""

import asyncio
import logging
import pytz
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.config import get_settings
from src.models.approval import ApprovalRequest
from src.models.compoff import CompoffAvailRequest, CompoffCreditRequest
from src.models.employee import Employee
from src.models.regularization import RegularizationRequest
from src.services.email_service import EmailService

logger = logging.getLogger(__name__)


class WorkflowEmailService:
    """Service for sending workflow-related email notifications"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.email_service = EmailService()
        self.settings = get_settings()

    def _convert_utc_to_timezone(self, utc_datetime: datetime, timezone_str: str = None) -> str:
        """Convert UTC datetime to specified timezone and format it"""
        if timezone_str:
            try:
                target_tz = pytz.timezone(timezone_str)
                # Ensure utc_datetime is timezone-aware
                if utc_datetime.tzinfo is None:
                    utc_datetime = pytz.UTC.localize(utc_datetime)
                local_datetime = utc_datetime.astimezone(target_tz)
                return local_datetime.strftime("%B %d, %Y at %I:%M %p")
            except Exception as e:
                logger.warning(f"Failed to convert timezone: {str(e)}")

        # Fallback to default app timezone
        try:
            app_tz = pytz.timezone(self.settings.app_timezone)
            if utc_datetime.tzinfo is None:
                utc_datetime = pytz.UTC.localize(utc_datetime)
            local_datetime = utc_datetime.astimezone(app_tz)
            return local_datetime.strftime("%B %d, %Y at %I:%M %p")
        except Exception:
            # Final fallback - use UTC
            return utc_datetime.strftime("%B %d, %Y at %I:%M %p")

    async def _get_employee_with_manager(
        self, employee_id: UUID
    ) -> tuple[Employee, Optional[Employee]]:
        """Get employee and their manager details"""
        result = await self.session.execute(
            select(Employee)
            .options(selectinload(Employee.manager_l1))
            .where(Employee.id == employee_id)
        )
        employee = result.scalar_one_or_none()

        if not employee:
            raise ValueError(f"Employee {employee_id} not found")

        manager = employee.manager_l1 if hasattr(employee, "manager_l1") else None
        return employee, manager

    async def send_regularization_request_submitted(
        self,
        regularization_request: RegularizationRequest,
        employee: Optional[Employee] = None,
        manager: Optional[Employee] = None,
        client_timezone: str = None,
    ) -> bool:
        """Send email notification when regularization request is submitted"""
        print("🔔 WORKFLOW_EMAIL_DEBUG: ========== WORKFLOW EMAIL SERVICE START ==========")
        print(f"🔔 WORKFLOW_EMAIL_DEBUG: Method called with request ID: {regularization_request.id}")
        print(f"🔔 WORKFLOW_EMAIL_DEBUG: Employee provided: {employee is not None}")
        print(f"🔔 WORKFLOW_EMAIL_DEBUG: Manager provided: {manager is not None}")

        try:
            # Get employee and manager if not provided
            if not employee or not manager:
                print("🔔 WORKFLOW_EMAIL_DEBUG: Need to fetch employee/manager from database...")
                employee, manager = await self._get_employee_with_manager(
                    regularization_request.employee_id
                )
                print(f"🔔 WORKFLOW_EMAIL_DEBUG: Fetched employee: {employee.first_name if employee else 'None'}")
                print(f"🔔 WORKFLOW_EMAIL_DEBUG: Fetched manager: {manager.first_name if manager else 'None'}")

            if not manager:
                print("🔔 WORKFLOW_EMAIL_DEBUG: ❌ CRITICAL: Manager not found!")
                logger.warning(f"Manager not found for employee {regularization_request.employee_id}")
                return False

            if not manager.email:
                print(f"🔔 WORKFLOW_EMAIL_DEBUG: ❌ CRITICAL: Manager {manager.first_name} {manager.last_name} has no email!")
                logger.warning(
                    f"Manager not found or has no email for employee {regularization_request.employee_id}"
                )
                return False

            print(f"🔔 WORKFLOW_EMAIL_DEBUG: ✅ Manager email found: {manager.email}")

            # Prepare template data for the enhanced template
            print("🔔 WORKFLOW_EMAIL_DEBUG: Preparing template data...")

            # Format reason code properly (extract just the enum value without class prefix)
            reason_code = regularization_request.reason_code
            if hasattr(reason_code, 'value'):
                # It's an enum, get the value
                reason_text = reason_code.value.replace("_", " ").title()
            elif hasattr(reason_code, 'name'):
                # It's an enum, get the name
                reason_text = reason_code.name.replace("_", " ").title()
            else:
                # It's a string, clean it up
                reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

            # Convert submission date to user's timezone
            submission_date_formatted = self._convert_utc_to_timezone(
                regularization_request.created_at,
                client_timezone
            )

            template_data = {
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "manager_name": f"{manager.first_name} {manager.last_name}",
                "date": regularization_request.regularization_date.strftime("%B %d, %Y"),
                "reason": reason_text,
                "location": "Office",  # Default location since location field doesn't exist
                "submission_date": submission_date_formatted,
                "employee_id": employee.employee_id or str(employee.id)[:8],
                "employee_comment": regularization_request.employee_comment or "No additional comments provided",
                "approval_link": (
                    f"{self.settings.frontend_url}/manager/approvals/regularization/{regularization_request.id}"
                    if hasattr(self.settings, "frontend_url") and self.settings.frontend_url
                    else f"/manager/approvals/regularization/{regularization_request.id}"
                ),
            }

            print("🔔 WORKFLOW_EMAIL_DEBUG: Template data prepared:")
            for key, value in template_data.items():
                print(f"🔔 WORKFLOW_EMAIL_DEBUG:   {key}: {value}")

            # Send email to manager with employee CC
            print("🔔 WORKFLOW_EMAIL_DEBUG: Calling email_service.send_workflow_email...")
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: Template: regularization_request_submitted")
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: To: {manager.email}")
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: CC: {employee.email}")

            success = await self.email_service.send_workflow_email(
                template_name="regularization_request_submitted",
                to_employee=manager,
                template_data=template_data,
                cc_employees=[employee],
                manager=manager,
            )

            print(f"🔔 WORKFLOW_EMAIL_DEBUG: Email service returned success: {success}")

            if success:
                print("🔔 WORKFLOW_EMAIL_DEBUG: ✅ Email sent successfully!")
                logger.info(
                    f"Regularization request email sent to manager {manager.email} for request {regularization_request.id}"
                )
            else:
                print("🔔 WORKFLOW_EMAIL_DEBUG: ❌ Email service returned failure!")
                logger.error(
                    f"Failed to send regularization request email to manager {manager.email}"
                )

            return success

        except Exception as e:
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: ❌ EXCEPTION in workflow email service!")
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: Exception type: {type(e).__name__}")
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: Exception message: {str(e)}")
            import traceback
            print(f"🔔 WORKFLOW_EMAIL_DEBUG: Full traceback: {traceback.format_exc()}")
            logger.error(f"Error sending regularization request email: {str(e)}")
            return False
        finally:
            print("🔔 WORKFLOW_EMAIL_DEBUG: ========== WORKFLOW EMAIL SERVICE END ==========")

    async def send_compoff_request_submitted(
        self,
        compoff_request: CompoffCreditRequest,
        employee: Optional[Employee] = None,
        manager: Optional[Employee] = None,
    ) -> bool:
        """Send email notification when comp-off request is submitted"""
        try:
            # Get employee and manager if not provided
            if not employee or not manager:
                employee, manager = await self._get_employee_with_manager(
                    compoff_request.employee_id
                )

            if not manager or not manager.email:
                logger.warning(
                    f"Manager not found or has no email for employee {compoff_request.employee_id}"
                )
                return False

            # Determine work context
            work_context = "Holiday/Weekend"
            if compoff_request.is_holiday:
                work_context = "Holiday"
            elif compoff_request.is_weekend:
                work_context = "Weekend"
            elif hasattr(compoff_request, "is_wo_shift") and compoff_request.is_wo_shift:
                work_context = "Outside Shift Hours"

            # Prepare template data
            template_data = {
                "work_date": compoff_request.work_date.strftime("%B %d, %Y"),
                "work_context": work_context,
                "employee_remarks": compoff_request.employee_comment or "No remarks provided",
                "requested_date": compoff_request.work_date.strftime(
                    "%B %d, %Y"
                ),  # Assuming same date for now
                "credits_requested": str(compoff_request.credits_earned),
                "portal_link": (
                    f"{self.settings.frontend_url}/approvals/compoff/{compoff_request.id}"
                    if hasattr(self.settings, "frontend_url")
                    else "#"
                ),
            }

            # Send email to manager
            success = await self.email_service.send_workflow_email(
                template_name="compoff_request_submitted",
                to_employee=manager,
                template_data=template_data,
                manager=manager,
            )

            if success:
                logger.info(
                    f"Comp-off request email sent to manager {manager.email} for request {compoff_request.id}"
                )
            else:
                logger.error(f"Failed to send comp-off request email to manager {manager.email}")

            return success

        except Exception as e:
            logger.error(f"Error sending comp-off request email: {str(e)}")
            return False

    async def send_compoff_approved(
        self,
        compoff_request: CompoffCreditRequest,
        employee: Optional[Employee] = None,
        manager: Optional[Employee] = None,
        approval_date: Optional[datetime] = None,
    ) -> bool:
        """Send email notification when comp-off is approved"""
        try:
            # Get employee if not provided
            if not employee:
                employee, _ = await self._get_employee_with_manager(compoff_request.employee_id)

            if not employee.email:
                logger.warning(f"Employee {compoff_request.employee_id} has no email address")
                return False

            # Get manager if not provided
            if not manager:
                _, manager = await self._get_employee_with_manager(compoff_request.employee_id)

            # Prepare template data
            template_data = {
                "work_date": compoff_request.work_date.strftime("%B %d, %Y"),
                "requested_date": compoff_request.work_date.strftime(
                    "%B %d, %Y"
                ),  # Assuming same date
                "credits_approved": str(compoff_request.credits_earned),
                "manager_name": (
                    f"{manager.first_name} {manager.last_name}".strip()
                    if manager
                    else "Your Manager"
                ),
                "approval_date": (approval_date or datetime.now()).strftime(
                    "%B %d, %Y at %I:%M %p"
                ),
            }

            # Send email to employee
            success = await self.email_service.send_workflow_email(
                template_name="compoff_approved",
                to_employee=employee,
                template_data=template_data,
                manager=manager,
            )

            if success:
                logger.info(
                    f"Comp-off approval email sent to employee {employee.email} for request {compoff_request.id}"
                )
            else:
                logger.error(f"Failed to send comp-off approval email to employee {employee.email}")

            return success

        except Exception as e:
            logger.error(f"Error sending comp-off approval email: {str(e)}")
            return False

    async def send_compoff_rejected(
        self,
        compoff_request: CompoffCreditRequest,
        rejection_comments: str,
        employee: Optional[Employee] = None,
        manager: Optional[Employee] = None,
        rejection_date: Optional[datetime] = None,
    ) -> bool:
        """Send email notification when comp-off is rejected"""
        try:
            # Get employee if not provided
            if not employee:
                employee, _ = await self._get_employee_with_manager(compoff_request.employee_id)

            if not employee.email:
                logger.warning(f"Employee {compoff_request.employee_id} has no email address")
                return False

            # Get manager if not provided
            if not manager:
                _, manager = await self._get_employee_with_manager(compoff_request.employee_id)

            # Prepare template data
            template_data = {
                "work_date": compoff_request.work_date.strftime("%B %d, %Y"),
                "requested_date": compoff_request.work_date.strftime(
                    "%B %d, %Y"
                ),  # Assuming same date
                "manager_name": (
                    f"{manager.first_name} {manager.last_name}".strip()
                    if manager
                    else "Your Manager"
                ),
                "rejection_date": (rejection_date or datetime.now()).strftime(
                    "%B %d, %Y at %I:%M %p"
                ),
                "rejection_comments": rejection_comments or "No specific reason provided",
            }

            # Send email to employee
            success = await self.email_service.send_workflow_email(
                template_name="compoff_rejected",
                to_employee=employee,
                template_data=template_data,
                manager=manager,
            )

            if success:
                logger.info(
                    f"Comp-off rejection email sent to employee {employee.email} for request {compoff_request.id}"
                )
            else:
                logger.error(
                    f"Failed to send comp-off rejection email to employee {employee.email}"
                )

            return success

        except Exception as e:
            logger.error(f"Error sending comp-off rejection email: {str(e)}")
            return False

    async def send_approval_status_update(
        self,
        approval_request: ApprovalRequest,
        new_status: str,
        comments: Optional[str] = None,
        approver: Optional[Employee] = None,
    ) -> bool:
        """Send appropriate email based on approval status change"""
        try:
            entity_type = approval_request.entity_type.lower()

            if entity_type in ["compoff", "compoff_credit"]:
                # Get comp-off request
                result = await self.session.execute(
                    select(CompoffCreditRequest).where(
                        CompoffCreditRequest.id == approval_request.entity_id
                    )
                )
                compoff_request = result.scalar_one_or_none()

                if not compoff_request:
                    logger.error(f"Comp-off request {approval_request.entity_id} not found")
                    return False

                if new_status.upper() == "APPROVED":
                    return await self.send_compoff_approved(
                        compoff_request=compoff_request,
                        manager=approver,
                        approval_date=datetime.now(),
                    )
                elif new_status.upper() == "REJECTED":
                    return await self.send_compoff_rejected(
                        compoff_request=compoff_request,
                        rejection_comments=comments or "Request was rejected",
                        manager=approver,
                        rejection_date=datetime.now(),
                    )

            # Add similar logic for regularization and other request types
            elif entity_type == "regularization":
                # For now, just log - can be extended later
                logger.info(
                    f"Regularization request {approval_request.entity_id} status updated to {new_status}"
                )
                return True

            return True

        except Exception as e:
            logger.error(f"Error sending approval status update email: {str(e)}")
            return False

    async def send_regularization_approved(
        self,
        regularization_request: "RegularizationRequest",
        employee: Optional[Employee] = None,
        manager: Optional[Employee] = None,
        template_data: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Send email notification when regularization request is approved"""
        print("✅ APPROVAL_EMAIL_DEBUG: ========== REGULARIZATION APPROVED EMAIL START ==========")
        print(f"✅ APPROVAL_EMAIL_DEBUG: Sending approval email for request {regularization_request.id}")

        try:
            # Get employee if not provided
            if not employee:
                employee, _ = await self._get_employee_with_manager(regularization_request.employee_id)

            if not employee.email:
                print(f"✅ APPROVAL_EMAIL_DEBUG: ❌ Employee {regularization_request.employee_id} has no email")
                logger.warning(f"Employee {regularization_request.employee_id} has no email address")
                return False

            print(f"✅ APPROVAL_EMAIL_DEBUG: Employee email: {employee.email}")

            # Use provided template data or create default
            if not template_data:
                # Format reason code properly
                reason_code = regularization_request.reason_code
                if hasattr(reason_code, 'value'):
                    reason_text = reason_code.value.replace("_", " ").title()
                elif hasattr(reason_code, 'name'):
                    reason_text = reason_code.name.replace("_", " ").title()
                else:
                    reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

                template_data = {
                    "employee_name": f"{employee.first_name} {employee.last_name}",
                    "date": regularization_request.regularization_date.strftime("%B %d, %Y"),
                    "reason": reason_text,
                    "location": "Office",  # Default location since location field doesn't exist
                    "manager_name": f"{manager.first_name} {manager.last_name}" if manager else "Your Manager",
                    "approval_date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
                    "decision_reason": regularization_request.decision_reason or "No additional notes",
                    "employee_comment": regularization_request.employee_comment or "No additional comments provided",
                    "portal_link": "/attendance/regularization",
                }

            print("✅ APPROVAL_EMAIL_DEBUG: Final template data:")
            for key, value in template_data.items():
                print(f"✅ APPROVAL_EMAIL_DEBUG:   {key}: {value}")

            # Send email to employee with manager CC
            success = await self.email_service.send_workflow_email(
                template_name="regularization_approved",
                to_employee=employee,
                template_data=template_data,
                cc_employees=[manager],
                manager=manager,
            )

            print(f"✅ APPROVAL_EMAIL_DEBUG: Email service returned: {success}")

            if success:
                logger.info(f"Regularization approval email sent to {employee.email} for request {regularization_request.id}")
            else:
                logger.error(f"Failed to send regularization approval email to {employee.email}")

            return success

        except Exception as e:
            print(f"✅ APPROVAL_EMAIL_DEBUG: ❌ Exception in approval email: {str(e)}")
            import traceback
            print(f"✅ APPROVAL_EMAIL_DEBUG: Full traceback: {traceback.format_exc()}")
            logger.error(f"Error sending regularization approval email: {str(e)}")
            return False
        finally:
            print("✅ APPROVAL_EMAIL_DEBUG: ========== REGULARIZATION APPROVED EMAIL END ==========")

    async def send_regularization_rejected(
        self,
        regularization_request: "RegularizationRequest",
        employee: Optional[Employee] = None,
        manager: Optional[Employee] = None,
        template_data: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Send email notification when regularization request is rejected"""
        print("❌ REJECTION_EMAIL_DEBUG: ========== REGULARIZATION REJECTED EMAIL START ==========")
        print(f"❌ REJECTION_EMAIL_DEBUG: Sending rejection email for request {regularization_request.id}")

        try:
            # Get employee if not provided
            if not employee:
                employee, _ = await self._get_employee_with_manager(regularization_request.employee_id)

            if not employee.email:
                print(f"❌ REJECTION_EMAIL_DEBUG: ❌ Employee {regularization_request.employee_id} has no email")
                logger.warning(f"Employee {regularization_request.employee_id} has no email address")
                return False

            print(f"❌ REJECTION_EMAIL_DEBUG: Employee email: {employee.email}")

            # Use provided template data or create default
            if not template_data:
                # Format reason code properly
                reason_code = regularization_request.reason_code
                if hasattr(reason_code, 'value'):
                    reason_text = reason_code.value.replace("_", " ").title()
                elif hasattr(reason_code, 'name'):
                    reason_text = reason_code.name.replace("_", " ").title()
                else:
                    reason_text = str(reason_code).split('.')[-1].replace("_", " ").title()

                template_data = {
                    "employee_name": f"{employee.first_name} {employee.last_name}",
                    "date": regularization_request.regularization_date.strftime("%B %d, %Y"),
                    "reason": reason_text,
                    "location": "Office",  # Default location since location field doesn't exist
                    "manager_name": f"{manager.first_name} {manager.last_name}" if manager else "Your Manager",
                    "rejection_date": datetime.now().strftime("%B %d, %Y at %I:%M %p"),
                    "decision_reason": regularization_request.decision_reason or "No specific reason provided",
                    "employee_comment": regularization_request.employee_comment or "No additional comments provided",
                    "portal_link": "/attendance/regularization",
                }

            print("❌ REJECTION_EMAIL_DEBUG: Final template data:")
            for key, value in template_data.items():
                print(f"❌ REJECTION_EMAIL_DEBUG:   {key}: {value}")

            # Send email to employee with manager CC
            success = await self.email_service.send_workflow_email(
                template_name="regularization_rejected",
                to_employee=employee,
                template_data=template_data,
                cc_employees=[manager],
                manager=manager,
            )

            print(f"❌ REJECTION_EMAIL_DEBUG: Email service returned: {success}")

            if success:
                logger.info(f"Regularization rejection email sent to {employee.email} for request {regularization_request.id}")
            else:
                logger.error(f"Failed to send regularization rejection email to {employee.email}")

            return success

        except Exception as e:
            print(f"❌ REJECTION_EMAIL_DEBUG: ❌ Exception in rejection email: {str(e)}")
            import traceback
            print(f"❌ REJECTION_EMAIL_DEBUG: Full traceback: {traceback.format_exc()}")
            logger.error(f"Error sending regularization rejection email: {str(e)}")
            return False
        finally:
            print("❌ REJECTION_EMAIL_DEBUG: ========== REGULARIZATION REJECTED EMAIL END ==========")


# Helper function to send workflow emails asynchronously
async def send_workflow_email_async(session: AsyncSession, template_name: str, **kwargs) -> bool:
    """Helper function to send workflow emails asynchronously"""
    try:
        workflow_email_service = WorkflowEmailService(session)

        if template_name == "regularization_request_submitted":
            return await workflow_email_service.send_regularization_request_submitted(**kwargs)
        elif template_name == "compoff_request_submitted":
            return await workflow_email_service.send_compoff_request_submitted(**kwargs)
        elif template_name == "compoff_approved":
            return await workflow_email_service.send_compoff_approved(**kwargs)
        elif template_name == "compoff_rejected":
            return await workflow_email_service.send_compoff_rejected(**kwargs)
        else:
            logger.error(f"Unknown email template: {template_name}")
            return False

    except Exception as e:
        logger.error(f"Error in send_workflow_email_async: {str(e)}")
        return False


# Fire-and-forget email sending (non-blocking)
def send_workflow_email_background(session: AsyncSession, template_name: str, **kwargs):
    """Send workflow email in background (fire-and-forget)"""
    try:
        # Create a new task to send email without blocking
        asyncio.create_task(send_workflow_email_async(session, template_name, **kwargs))
    except Exception as e:
        logger.error(f"Error creating background email task: {str(e)}")
