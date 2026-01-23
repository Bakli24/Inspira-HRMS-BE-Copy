import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.enums import AuditActionEnum, ModuleEnum
from src.models.approval import ApprovalRequest, ApprovalStatus, ApprovalType, ApprovalWorkflow
from src.models.compoff import CompOff, CompoffAvailRequest, CompOffBalance, CompoffCreditRequest
from src.models.employee import Employee
from src.models.leave import Holiday, LeaveApplication, LeaveStatus, LeaveType
from src.models.punch import PunchRecord
from src.models.location import Location
from src.models.country import Country
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class CompOffService(BaseService[CompoffCreditRequest]):
    """CompOff service with BaseService inheritance"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, CompoffCreditRequest)

    async def create_compoff_credit_request_validated(
        self, request_data: dict
    ) -> CompoffCreditRequest:
        """Create comp-off credit request with validation"""
        # Add validation
        employee_id = validate.validate_uuid(request_data.get("employee_id"), "Employee ID")
        validate.validate_required_field(request_data.get("work_date"), "Work Date")
        validate.validate_positive_number(request_data.get("hours_worked", 0), "Hours Worked")

        # Use BaseService create method
        request_data["employee_id"] = employee_id
        compoff_request = await self.create(request_data)

        # Send email notification to manager
        try:
            from src.services.workflow_email_service import WorkflowEmailService

            email_service = WorkflowEmailService(self.db)
            await email_service.send_compoff_request_submitted(compoff_request=compoff_request)
        except Exception as e:
            # Log error but don't fail the request creation
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Failed to send comp-off request email: {str(e)}")

        return compoff_request

    async def get_employee_compoff_balance(self, employee_id: UUID) -> dict:
        """Get employee's comp-off balance with validation"""
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        # This would use existing utility functions but with validation
        # Implementation would call the existing utility functions
        return await get_available_compoff_balance(self.db, employee_id)

    async def create_compoff_avail_request_validated(
        self, request_data: dict
    ) -> CompoffAvailRequest:
        """Create comp-off availability request with validation"""
        # Add validation
        employee_id = validate.validate_uuid(request_data.get("employee_id"), "Employee ID")
        validate.validate_required_field(request_data.get("request_date"), "Request Date")
        validate.validate_positive_number(
            request_data.get("credits_requested", 0), "Credits Requested"
        )

        request_data["employee_id"] = employee_id
        return await create_compoff_avail_request(self.db, **request_data)

    async def process_retroactive_holiday_credits(
        self, holiday_date: date, states: List[str] = None
    ) -> int:
        """
        Scan for employees who worked on a specific date and trigger comp-off credits
        if that date is now marked as a holiday.
        """
        print(f"🔍 COMPOFF_RETROACTIVE: Processing credits for {holiday_date} (States: {states})")
        
        # 1. Find all complete punches on that date
        # Grade validation and duplicate checks are handled inside auto_generate_compoff_credit_request
        query = select(PunchRecord).where(
            and_(
                PunchRecord.date == holiday_date,
                PunchRecord.punch_in.isnot(None),
                PunchRecord.punch_out.isnot(None)
            )
        )
        
        # ALWAYS filter by country (India only) for comp-off credits
        query = query.join(Employee, PunchRecord.employee_id == Employee.id).join(
            Location, or_(
                Employee.work_location_id == Location.id,
                Employee.base_location_id == Location.id
            )
        ).join(Country, Location.country_id == Country.id).where(Country.iso_code_2 == "IN")

        if states and len(states) > 0:
            # Filter by employee state
            # A holiday applies if any of its states match the employee's work or base state
            # OR if the holiday is company-wide (empty state array - handled by caller not passing states)
            query = query.where(Location.state.in_(states))
            
        result = await self.db.execute(query)
        punches = result.scalars().all()
        
        print(f"🔍 COMPOFF_RETROACTIVE: Found {len(punches)} potential punches to check")
        
        count = 0
        for punch in punches:
            # 2. Trigger auto-generation
            # This handles grade checks (M0-M3) and existing request checks
            try:
                res = await auto_generate_compoff_credit_request(
                    session=self.db,
                    employee_id=punch.employee_id,
                    punch_in=punch.punch_in,
                    punch_out=punch.punch_out,
                    work_type="HOLIDAY",
                    source_punch_id=punch.punch_id
                )
                if res:
                    count += 1
            except Exception as e:
                print(f"❌ COMPOFF_RETROACTIVE: Error processing employee {punch.employee_id}: {e}")
                
        print(f"✅ COMPOFF_RETROACTIVE: Generated {count} retroactive credit requests")
        return count


# ------------------------------
# Credit Rules for CompOff
# ------------------------------
def calculate_comp_off_credit(hours: float) -> float:
    """Calculate comp-off credits based on hours worked"""
    if hours < 4:
        return 0.0
    elif hours < 8:
        return 0.5
    else:
        return 1.0


def get_work_type(is_weekend: bool, is_roster_week_off: bool, is_wo_shift: bool, is_holiday: bool = False) -> str:
    """Determine work type for comp-off eligibility - WO shifts and Public Holidays are eligible"""
    if is_wo_shift:
        return "WO_SHIFT"
    elif is_holiday:
        return "HOLIDAY"
    return "REGULAR"


# ------------------------------
# Auto Generate CompOff Request from Punch Record
# ------------------------------

async def create_compoff_auto_trigger_audit(
    session: AsyncSession,
    employee_id: UUID,
    punch_in: datetime,
    punch_out: datetime,
    work_type: str,
    rejection_reason: str,
    employee_grade_code: Optional[str] = None,
    source_punch_id: Optional[UUID] = None,
) -> None:
    """
    Create audit trail for rejected comp-off auto-trigger attempts.

    This function logs when an employee is not eligible for auto comp-off generation
    due to grade restrictions or other business rules.
    """
    from src.services.audit_service import AuditService

    # Calculate work hours for audit context
    work_date = punch_in.date()
    hours_worked = (punch_out - punch_in).total_seconds() / 3600
    credit_amount = calculate_comp_off_credit(hours_worked)

    # Create audit log entry
    audit_service = AuditService(session)
    await audit_service.log_action(
        employee_id=employee_id,
        module=ModuleEnum.COMP_OFF,
        action=AuditActionEnum.SYSTEM,
        resource_type="compoff_auto_trigger_rejection",
        resource_id=str(source_punch_id) if source_punch_id else f"punch_{employee_id}_{work_date}",
        details={
            "employee_id": str(employee_id),
            "work_date": work_date.isoformat(),
            "work_type": work_type,
            "punch_in": punch_in.isoformat(),
            "punch_out": punch_out.isoformat(),
            "hours_worked": hours_worked,
            "potential_credits": float(credit_amount),
            "employee_grade_code": employee_grade_code,
            "rejection_reason": rejection_reason,
            "source_punch_id": str(source_punch_id) if source_punch_id else None,
            "eligible_grades": ["M0", "M1", "M2", "M3"],
            "auto_trigger_attempted": True,
            "auto_trigger_successful": False
        }
    )

    print(f"📝 AUDIT_TRAIL: Recorded comp-off auto-trigger rejection for employee {employee_id}")


async def create_compoff_auto_trigger_audit_success(
    session: AsyncSession,
    employee_id: UUID,
    punch_in: datetime,
    punch_out: datetime,
    work_type: str,
    employee_grade_code: str,
    credit_request_id: UUID,
    credit_amount: Decimal,
    source_punch_id: Optional[UUID] = None,
) -> None:
    """
    Create audit trail for successful comp-off auto-trigger attempts.

    This function logs when a comp-off credit request is successfully auto-generated.
    """
    from src.services.audit_service import AuditService

    # Calculate work details for audit context
    work_date = punch_in.date()
    hours_worked = (punch_out - punch_in).total_seconds() / 3600

    # Create audit log entry
    audit_service = AuditService(session)
    await audit_service.log_action(
        employee_id=employee_id,
        module=ModuleEnum.COMP_OFF,
        action=AuditActionEnum.CREATE,
        resource_type="compoff_auto_trigger_success",
        resource_id=str(credit_request_id),
        details={
            "employee_id": str(employee_id),
            "credit_request_id": str(credit_request_id),
            "work_date": work_date.isoformat(),
            "work_type": work_type,
            "punch_in": punch_in.isoformat(),
            "punch_out": punch_out.isoformat(),
            "hours_worked": hours_worked,
            "credits_earned": float(credit_amount),
            "employee_grade_code": employee_grade_code,
            "source_punch_id": str(source_punch_id) if source_punch_id else None,
            "eligible_grades": ["M0", "M1", "M2", "M3"],
            "auto_trigger_attempted": True,
            "auto_trigger_successful": True
        }
    )

    print(f"📝 AUDIT_TRAIL: Recorded successful comp-off auto-trigger for employee {employee_id}")


async def create_async_notification(
    session: AsyncSession,
    recipient_id: UUID,
    notification_type,
    category,
    title: str,
    message: str,
    priority=None,
    action_text: str = None,
    action_url: str = None,
    reference_type: str = None,
    reference_id=None,
    approval_request_id=None,
):
    """Helper function to create notifications in async context"""
    print("🔔 NOTIFICATION_DEBUG: Starting notification creation")
    print(f"🔔 NOTIFICATION_DEBUG: Recipient: {recipient_id}, Type: {notification_type}")
    print(f"🔔 NOTIFICATION_DEBUG: Title: {title}")

    from src.models.notification import Notification, NotificationPriority

    print("🔔 NOTIFICATION_DEBUG: Creating Notification object...")
    notification = Notification(
        recipient_id=recipient_id,
        notification_type=notification_type,
        category=category,
        title=title,
        message=message,
        priority=priority or NotificationPriority.NORMAL,
        action_text=action_text,
        action_url=action_url,
        reference_type=reference_type,
        reference_id=reference_id,
        approval_request_id=approval_request_id,
        notification_metadata={},
        tags=[],
    )
    print("🔔 NOTIFICATION_DEBUG: Notification object created successfully")

    print("🔔 NOTIFICATION_DEBUG: Adding notification to session...")
    session.add(notification)
    print("🔔 NOTIFICATION_DEBUG: Notification added to session successfully")
    # Don't flush or commit - let the parent transaction handle it
    return notification


async def mark_approval_notifications_actioned(session: AsyncSession, approval_request_id: int):
    """
    Mark all ACTION notifications linked to an approval request as actioned.
    Ensures 'Take Action' buttons disappear once processed.
    """
    from src.models.notification import Notification, NotificationType

    print(f"🔔 NOTIFICATION_DEBUG: Marking notifications actioned for approval {approval_request_id}")

    try:
        # Find all pending ACTION notifications for this approval
        query = select(Notification).where(
            and_(
                Notification.approval_request_id == approval_request_id,
                Notification.notification_type == NotificationType.ACTION,
                Notification.is_actioned == False,
            )
        )
        result = await session.execute(query)
        notifications = result.scalars().all()

        for notification in notifications:
            print(f"🔔 NOTIFICATION_DEBUG: Marking notification {notification.id} as actioned")
            notification.mark_as_actioned()

        if notifications:
            await session.flush()
            print(f"🔔 NOTIFICATION_DEBUG: Successfully actioned {len(notifications)} notifications")
    except Exception as e:
        print(f"🔔 NOTIFICATION_DEBUG: Error marking notifications as actioned: {str(e)}")
        # Don't raise error to avoid breaking main workflow



async def auto_generate_compoff_credit_request(
    session: AsyncSession,
    employee_id: UUID,
    punch_in: datetime,
    punch_out: datetime,
    work_type: str,
    source_punch_id: Optional[UUID] = None,
) -> Optional[CompoffCreditRequest]:
    """
    Create a compoff credit request when employee works on WO (Work On) shift or Public Holiday.

    BUSINESS RULE: Comp-off is eligible for:
    1. WO shifts mapped in roster
    2. Public holidays (PH)
    Weekend work does NOT qualify for comp-off.

    GRADE VALIDATION: Only employees with grades M0, M1, M2, M3 are eligible.

    This replaces the old auto_generate_compoff function.
    """
    # Validate inputs
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    if source_punch_id:
        source_punch_id = validate.validate_uuid(source_punch_id, "Source Punch ID")

    # Get employee details first to check grade and country eligibility
    employee_result = await session.execute(
        select(Employee).options(
            selectinload(Employee.grade),
            selectinload(Employee.work_location).selectinload(Location.country),
            selectinload(Employee.base_location).selectinload(Location.country)
        ).where(Employee.id == employee_id)
    )
    employee = employee_result.scalar_one_or_none()
    if not employee:
        raise ValueError(f"Employee {employee_id} not found")

    # 1. Check Country Eligibility (India Only)
    # Check work location first, then fallback to base location
    location = employee.work_location or employee.base_location
    country_code = location.country.iso_code_2 if (location and location.country) else None
    
    if country_code != "IN":
        # Create audit trail for rejected auto-trigger (Country restricted)
        await create_compoff_auto_trigger_audit(
            session=session,
            employee_id=employee_id,
            punch_in=punch_in,
            punch_out=punch_out,
            work_type=work_type,
            rejection_reason=f"Comp-off credits are only applicable for employees based in India. Current region: {country_code or 'Unknown'}",
            employee_grade_code=employee.grade.code if employee.grade else None,
            source_punch_id=source_punch_id
        )
        print(f"🚫 COMPOFF_AUTO_TRIGGER: Employee {employee.employee_id} not eligible (Region: {country_code or 'Unknown'})")
        return None

    # 2. Check grade eligibility for auto comp-off generation
    eligible_grades = ["M0", "M1", "M2", "M3"]
    employee_grade_code = employee.grade.code if employee.grade else None

    if not employee_grade_code or employee_grade_code not in eligible_grades:
        # Create audit trail for rejected auto-trigger
        await create_compoff_auto_trigger_audit(
            session=session,
            employee_id=employee_id,
            punch_in=punch_in,
            punch_out=punch_out,
            work_type=work_type,
            rejection_reason=f"Employee grade '{employee_grade_code}' not eligible for auto comp-off generation. Eligible grades: {', '.join(eligible_grades)}",
            employee_grade_code=employee_grade_code,
            source_punch_id=source_punch_id
        )
        print(f"🚫 COMPOFF_AUTO_TRIGGER: Employee {employee.employee_id} (grade: {employee_grade_code}) not eligible for auto comp-off generation")
        return None

    print(f"✅ COMPOFF_AUTO_TRIGGER: Employee {employee.employee_id} (grade: {employee_grade_code}) is eligible for auto comp-off generation")

    from src.models.notification import NotificationCategory, NotificationPriority, NotificationType

    # Ensure timezone-naive datetimes for calculation
    if punch_in.tzinfo is not None:
        punch_in = punch_in.replace(tzinfo=None)
    if punch_out.tzinfo is not None:
        punch_out = punch_out.replace(tzinfo=None)

    work_date = punch_in.date()
    hours_worked = (punch_out - punch_in).total_seconds() / 3600
    credit_amount = calculate_comp_off_credit(hours_worked)

    # Only create request if eligible for credits
    if credit_amount <= 0:
        return None

    # Check if credit request already exists for this employee and date
    existing_request = await session.execute(
        select(CompoffCreditRequest).where(
            and_(
                CompoffCreditRequest.employee_id == employee_id,
                CompoffCreditRequest.work_date == work_date,
            )
        )
    )
    if existing_request.scalar_one_or_none():
        print(f"Comp-off credit request already exists for employee {employee_id} on {work_date}")
        return None

    # Get workflow for comp-off credit approval
    workflow_result = await session.execute(
        select(ApprovalWorkflow).where(ApprovalWorkflow.name == "compoff_credit")
    )
    workflow = workflow_result.scalar_one_or_none()
    if not workflow:
        raise ValueError("ApprovalWorkflow 'compoff_credit' not found")

    now = datetime.utcnow()

    # Create approval request first
    approval_request = ApprovalRequest(
        workflow_id=workflow.id,
        requester_id=employee_id,
        entity_type="compoff_credit",
        entity_id=workflow.id,
        current_step=1,
        status=ApprovalStatus.PENDING,
        request_data=json.dumps(
            {
                "punch_in": punch_in.isoformat(),
                "punch_out": punch_out.isoformat(),
                "credit_amount": float(credit_amount),
                "hours_worked": hours_worked,
                "work_date": work_date.isoformat(),
                "work_type": work_type,
            }
        ),
        created_at=now,
        updated_at=now,
    )
    session.add(approval_request)
    await session.commit()
    await session.refresh(approval_request)

    # Create the compoff credit request
    credit_request = CompoffCreditRequest(
        employee_id=employee_id,
        work_date=work_date,
        hours_worked=Decimal(str(hours_worked)),
        credit_amount=Decimal(str(credit_amount)),
        work_type=work_type,
        reason=f"Worked {hours_worked:.1f} hours on {work_type.lower().replace('_', ' ')}",
        approval_request_id=approval_request.id,
        source_punch_id=source_punch_id,
        status="PENDING",
    )
    session.add(credit_request)
    await session.commit()
    await session.refresh(credit_request)

    # Send notification to employee's manager (Action tab)
    if employee.manager_l1_id:
        print(f"🔔 NOTIFICATION_DEBUG: Manager L1 found: {employee.manager_l1_id}")
        manager_notification = await create_async_notification(
            session=session,
            recipient_id=employee.manager_l1_id,
            notification_type=NotificationType.ACTION,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Credit Approval Required",
            message=f"{employee.first_name} {employee.last_name} worked {hours_worked:.1f} hours on {work_date.strftime('%Y-%m-%d')} and earned {credit_amount} comp-off credit(s). Please review and approve.",
            priority=NotificationPriority.NORMAL,
            action_text="Review Approval",
            action_url=f"/approvals/inbox/{approval_request.id}",
            reference_type="compoff_credit_request",
            reference_id=credit_request.id,
            approval_request_id=approval_request.id,
        )
        print(
            f"🔔 NOTIFICATION_DEBUG: Manager notification created with ID: {manager_notification.id}"
        )
    else:
        print(f"⚠️ NOTIFICATION_WARNING: No manager L1 assigned to employee {employee.employee_id}")
        print("⚠️ NOTIFICATION_WARNING: Cannot send approval notification without a manager")

    # Get manager name for employee notification
    manager_name = "your manager"
    if employee.manager_l1_id:
        manager_result = await session.execute(
            select(Employee).where(Employee.id == employee.manager_l1_id)
        )
        manager = manager_result.scalar_one_or_none()
        if manager:
            manager_name = f"{manager.first_name} {manager.last_name}"

    # Send confirmation notification to employee (Information tab)
    employee_notification = await create_async_notification(
        session=session,
        recipient_id=employee_id,
        notification_type=NotificationType.READ,
        category=NotificationCategory.COMP_OFF,
        title="Comp-Off Credit Request Submitted",
        message=f"Your comp-off credit request for {credit_amount} credit(s) from working on {work_date.strftime('%Y-%m-%d')} has been submitted for approval to {manager_name}.",
        priority=NotificationPriority.NORMAL,
        reference_type="compoff_credit_request",
        reference_id=credit_request.id,
    )
    print(
        f"🔔 NOTIFICATION_DEBUG: Employee notification created with ID: {employee_notification.id}"
    )

    # CRITICAL: Commit all notifications to database
    try:
        await session.commit()
        print("✅ NOTIFICATION_COMMIT: All notifications committed to database")

        # Verify notifications were saved
        from src.models.notification import Notification

        if employee.manager_l1_id:
            verify_mgr = await session.execute(
                select(Notification).where(Notification.id == manager_notification.id)
            )
            if verify_mgr.scalar_one_or_none():
                print("✅ NOTIFICATION_VERIFY: Manager notification verified in database")
            else:
                print("❌ NOTIFICATION_ERROR: Manager notification not found after commit")

        verify_emp = await session.execute(
            select(Notification).where(Notification.id == employee_notification.id)
        )
        if verify_emp.scalar_one_or_none():
            print("✅ NOTIFICATION_VERIFY: Employee notification verified in database")
        else:
            print("❌ NOTIFICATION_ERROR: Employee notification not found after commit")

    except Exception as e:
        print(f"❌ NOTIFICATION_ERROR: Failed to commit notifications: {e}")
        import traceback

        traceback.print_exc()
        await session.rollback()
        raise

    # Create audit trail for successful auto-trigger
    await create_compoff_auto_trigger_audit_success(
        session=session,
        employee_id=employee_id,
        punch_in=punch_in,
        punch_out=punch_out,
        work_type=work_type,
        employee_grade_code=employee_grade_code,
        credit_request_id=credit_request.id,
        credit_amount=credit_amount,
        source_punch_id=source_punch_id
    )

    return credit_request


# ------------------------------
# Handle Approval Status Change
# ------------------------------
async def handle_compoff_credit_approval(
    session: AsyncSession,
    approval_request_id: int,
    new_status: ApprovalStatus,
    approver_id: UUID = None,
):
    """
    Handle approval/rejection of compoff credit requests.
    Creates CompOffBalance entry on approval.
    """
    # Validate inputs
    if approver_id:
        approver_id = validate.validate_uuid(approver_id, "Approver ID")

    print(f"🔧 CREDIT APPROVAL DEBUG - Processing approval {approval_request_id}")
    print(f"   Status: {new_status}, Approver: {approver_id}")

    from src.models.notification import NotificationCategory, NotificationPriority, NotificationType

    # Get approval request
    approval_result = await session.execute(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_request_id)
    )
    approval_request = approval_result.scalar_one_or_none()
    if not approval_request:
        raise ValueError(f"ApprovalRequest {approval_request_id} not found")

    # Get associated compoff credit request
    credit_result = await session.execute(
        select(CompoffCreditRequest).where(
            CompoffCreditRequest.approval_request_id == approval_request_id
        )
    )
    credit_request = credit_result.scalar_one_or_none()
    if not credit_request:
        raise ValueError(f"CompoffCreditRequest for approval {approval_request_id} not found")

    # Get employee details
    employee_result = await session.execute(
        select(Employee).where(Employee.id == approval_request.requester_id)
    )
    employee = employee_result.scalar_one_or_none()
    if not employee:
        raise ValueError(f"Employee {approval_request.requester_id} not found")

    now = datetime.utcnow()

    # Update both approval request and credit request status
    approval_request.status = new_status
    approval_request.updated_at = now

    credit_request.status = new_status.value
    credit_request.updated_at = now
    if approver_id:
        credit_request.approver_id = approver_id
        credit_request.approved_at = now

    if new_status == ApprovalStatus.APPROVED:
        print("   💰 Creating CompOffBalance entry...")

        # Create CompOffBalance entry (replacing old CompOff table)
        balance_entry = CompOffBalance(
            employee_id=credit_request.employee_id,
            earned_date=date.today(),
            work_date=credit_request.work_date,
            credits_earned=credit_request.credit_amount,
            credits_used=Decimal("0.0"),
            credits_available=credit_request.credit_amount,
            hours_worked=credit_request.hours_worked,
            was_holiday=(credit_request.work_type == "HOLIDAY"),
            was_weekend=(credit_request.work_type == "WEEKEND"),
            was_wo_shift=(credit_request.work_type == "WO_SHIFT"),
            expires_on=date.today() + timedelta(days=90),  # 90-day expiry rule
            source_punch_id=credit_request.source_punch_id,
            is_expired=False,
            is_active=True,
        )

        print(
            f"   💰 Balance entry created: {credit_request.credit_amount} credits, expires {date.today() + timedelta(days=90)}"
        )

        try:
            session.add(balance_entry)
            print("   💾 Committing balance to database...")
            await session.commit()
            await session.refresh(balance_entry)
            print(f"   ✅ Balance committed successfully: ID={balance_entry.id}")

            # Get approver details for notification
            approver_name = "your manager"
            if approver_id:
                approver_result = await session.execute(
                    select(Employee).where(Employee.id == approver_id)
                )
                approver = approver_result.scalar_one_or_none()
                if approver:
                    approver_name = f"{approver.first_name} {approver.last_name}"

            # Send approval notification to employee (Information tab)
            print("   📨 Creating approval notification for employee...")
            await create_async_notification(
                session=session,
                recipient_id=credit_request.employee_id,
                notification_type=NotificationType.READ,
                category=NotificationCategory.COMP_OFF,
                title="Comp-Off Credit Approved",
                message=f"Your comp-off credit of {credit_request.credit_amount} credit(s) for {credit_request.work_date.strftime('%Y-%m-%d')} has been approved by {approver_name} and added to your balance. Credits will expire on {balance_entry.expires_on.strftime('%Y-%m-%d')}.",
                priority=NotificationPriority.NORMAL,
                reference_type="compoff_balance",
                reference_id=balance_entry.id,
            )
            print("   ✅ Approval notification sent to employee!")

        except IntegrityError as e:
            await session.rollback()
            print(
                f"Failed to create CompOffBalance for {credit_request.employee_id} on {credit_request.work_date}: {str(e)}"
            )
            raise

    elif new_status == ApprovalStatus.REJECTED:
        # Get approver details for rejection notification
        approver_name = "your manager"
        if approver_id:
            approver_result = await session.execute(
                select(Employee).where(Employee.id == approver_id)
            )
            approver = approver_result.scalar_one_or_none()
            if approver:
                approver_name = f"{approver.first_name} {approver.last_name}"

        # Parse rejection reason from request data if available
        rejection_reason = ""
        try:
            request_data = json.loads(approval_request.request_data)
            rejection_reason = request_data.get("approval_comments", "")
            if rejection_reason:
                credit_request.rejection_reason = rejection_reason
        except (json.JSONDecodeError, TypeError):
            pass

        # Send rejection notification to employee (Information tab)
        await create_async_notification(
            session=session,
            recipient_id=credit_request.employee_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Credit Rejected",
            message=f"Your comp-off credit request for {credit_request.work_date.strftime('%Y-%m-%d')} has been rejected by {approver_name}.{' Reason: ' + rejection_reason if rejection_reason else ''}",
            priority=NotificationPriority.NORMAL,
            reference_type="compoff_credit_request",
            reference_id=credit_request.id,
        )

    await session.commit()


# ------------------------------
# Validation Functions
# ------------------------------
async def validate_compoff_avail_request(
    session: AsyncSession,
    employee_id: UUID,
    start_date: date,
    end_date: date,
    credits_requested: Decimal,
) -> Tuple[bool, List[str], List[str]]:
    """
    Validate compoff avail request against business rules.
    Returns: (is_valid, errors, warnings)
    """
    # Validate inputs
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    start_date, end_date = validate.validate_date_range(start_date, end_date)

    errors = []
    warnings = []

    # Basic date validation
    if end_date < start_date:
        errors.append("End date must be >= start date")

    # Check if employee has sufficient balance
    balance_result = await session.execute(
        select(func.sum(CompOffBalance.credits_available)).where(
            and_(
                CompOffBalance.employee_id == employee_id,
                CompOffBalance.is_active == True,
                CompOffBalance.is_expired == False,
                CompOffBalance.credits_available > 0,
            )
        )
    )
    available_balance = balance_result.scalar() or Decimal("0.0")

    if available_balance < credits_requested:
        errors.append(
            f"Insufficient balance. Available: {available_balance}, Requested: {credits_requested}"
        )

    # Check 90-day expiry rule - get earliest earned date of available credits
    if available_balance >= credits_requested:
        earliest_credits = await session.execute(
            select(CompOffBalance)
            .where(
                and_(
                    CompOffBalance.employee_id == employee_id,
                    CompOffBalance.is_active == True,
                    CompOffBalance.is_expired == False,
                    CompOffBalance.credits_available > 0,
                )
            )
            .order_by(CompOffBalance.earned_date.asc())
            .limit(int(float(credits_requested) * 2))  # Get more than needed
        )
        earliest_balance = earliest_credits.scalar()

        if earliest_balance:
            # Check if any credits are close to expiry
            days_until_expiry = (earliest_balance.expires_on - date.today()).days
            if days_until_expiry <= 7:
                warnings.append(f"Some credits expire soon ({days_until_expiry} days)")

            # COMMENTED OUT: This validation doesn't make business sense
            # Employees should be able to avail comp-off for any date once credits are approved
            # The earned_date is when credit was approved, not when work was done
            # if start_date < earliest_balance.earned_date:
            #     errors.append(
            #         f"Cannot avail comp-off for a date ({start_date}) before the earliest earned date ({earliest_balance.earned_date})"
            #     )

    # NEW VALIDATION: Check for existing approved leave applications on the requested dates
    leave_conflict_query = await session.execute(
        select(LeaveApplication)
        .where(
            and_(
                LeaveApplication.employee_id == employee_id,
                LeaveApplication.status == LeaveStatus.APPROVED,
                or_(
                    and_(
                        LeaveApplication.start_date <= end_date,
                        LeaveApplication.end_date >= start_date,
                    )
                ),
            )
        )
        .limit(1)
    )
    existing_leave = leave_conflict_query.scalar_one_or_none()
    
    if existing_leave:
        if existing_leave.start_date == existing_leave.end_date == start_date == end_date:
            # Single day conflict
            errors.append(f"You already have an approved leave on {start_date}")
        else:
            # Date range conflict
            conflict_start = max(existing_leave.start_date, start_date)
            conflict_end = min(existing_leave.end_date, end_date)
            if conflict_start == conflict_end:
                errors.append(f"You already have an approved leave on {conflict_start}")
            else:
                errors.append(f"You already have approved leave from {conflict_start} to {conflict_end}")

    # NEW VALIDATION: Check for public holidays on the requested dates
    # COMMENTED OUT: Employees can now apply for comp-off on public holidays
    # current_check_date = start_date
    # holiday_conflicts = []
    # while current_check_date <= end_date:
    #     holiday_query = await session.execute(
    #         select(Holiday)
    #         .where(
    #             and_(
    #                 Holiday.holiday_date == current_check_date,
    #                 Holiday.is_active == True,
    #             )
    #         )
    #         .limit(1)
    #     )
    #     holiday = holiday_query.scalar_one_or_none()
    #     if holiday:
    #         holiday_conflicts.append(f"{current_check_date} ({holiday.name})")
    #     current_check_date += timedelta(days=1)
    #
    # if holiday_conflicts:
    #     if len(holiday_conflicts) == 1:
    #         errors.append(f"You cannot apply for comp-off on a public holiday: {holiday_conflicts[0]}")
    #     else:
    #         errors.append(f"You cannot apply for comp-off on public holidays: {', '.join(holiday_conflicts)}")

    return len(errors) == 0, errors, warnings


async def get_available_compoff_balance(
    session: AsyncSession, employee_id: UUID
) -> Tuple[Decimal, List[CompOffBalance]]:
    """Get employee's available comp-off balance and balance details"""
    # Validate inputs
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    balance_result = await session.execute(
        select(CompOffBalance)
        .where(
            and_(
                CompOffBalance.employee_id == employee_id,
                CompOffBalance.is_active == True,
                CompOffBalance.is_expired == False,
                CompOffBalance.credits_available > 0,
            )
        )
        .order_by(CompOffBalance.earned_date.asc())  # FIFO order
    )
    balance_records = balance_result.scalars().all()

    total_balance = sum(record.credits_available for record in balance_records)
    return total_balance, balance_records


# ------------------------------
# Create Compoff Avail Request
# ------------------------------
async def create_compoff_avail_request(
    session: AsyncSession,
    employee_id: UUID,
    start_date: date,
    end_date: date,
    credits_requested: Decimal,
    reason: str,
) -> CompoffAvailRequest:
    """
    Create a new compoff avail request with validation.
    """
    # Validate inputs
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    start_date, end_date = validate.validate_date_range(start_date, end_date)
    validate.validate_required_field(reason, "Reason")
    validate.validate_positive_number(float(credits_requested), "Credits Requested")
    from src.models.notification import NotificationCategory, NotificationPriority, NotificationType

    # Validate the request
    is_valid, errors, warnings = await validate_compoff_avail_request(
        session, employee_id, start_date, end_date, credits_requested
    )

    if not is_valid:
        raise ValueError(f"Invalid compoff avail request: {'; '.join(errors)}")

    # Get workflow
    workflow_result = await session.execute(
        select(ApprovalWorkflow).where(ApprovalWorkflow.name == "avail_compoff")
    )
    workflow = workflow_result.scalar_one_or_none()
    if not workflow:
        raise ValueError("ApprovalWorkflow 'avail_compoff' not found")

    # Get employee details
    employee_result = await session.execute(select(Employee).where(Employee.id == employee_id))
    employee = employee_result.scalar_one_or_none()
    if not employee:
        raise ValueError(f"Employee {employee_id} not found")

    # Get balance records that will be used (FIFO)
    total_balance, balance_records = await get_available_compoff_balance(session, employee_id)
    balance_ids_to_use = []
    credits_allocated = Decimal("0.0")

    for balance in balance_records:
        if credits_allocated >= credits_requested:
            break
        balance_ids_to_use.append(str(balance.id))
        credits_allocated += min(balance.credits_available, credits_requested - credits_allocated)

    now = datetime.utcnow()
    total_days = (end_date - start_date).days + 1

    # Create approval request
    approval_request = ApprovalRequest(
        workflow_id=workflow.id,
        requester_id=employee_id,
        entity_type="compoff_avail",
        entity_id=workflow.id,
        current_step=1,
        status=ApprovalStatus.PENDING,
        request_data=json.dumps(
            {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "credits_requested": float(credits_requested),
                "total_days": total_days,
                "reason": reason,
            }
        ),
        created_at=now,
        updated_at=now,
    )
    session.add(approval_request)
    await session.commit()
    await session.refresh(approval_request)

    # Create compoff avail request
    avail_request = CompoffAvailRequest(
        employee_id=employee_id,
        start_date=start_date,
        end_date=end_date,
        credits_requested=credits_requested,
        reason=reason,
        approval_request_id=approval_request.id,
        balance_ids_used=balance_ids_to_use,
        status="PENDING",
    )
    session.add(avail_request)
    await session.commit()
    await session.refresh(avail_request)

    # Send notification to manager (Action tab)
    if employee.manager_l1_id:
        await create_async_notification(
            session=session,
            recipient_id=employee.manager_l1_id,
            notification_type=NotificationType.ACTION,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Avail Approval Required",
            message=f"{employee.first_name} {employee.last_name} has requested to avail {credits_requested} comp-off credit(s) from {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}. Reason: {reason}",
            priority=NotificationPriority.NORMAL,
            action_text="Review Request",
            action_url=f"/approvals/inbox/{approval_request.id}",
            reference_type="compoff_avail_request",
            reference_id=avail_request.id,
            approval_request_id=approval_request.id,
        )

    # Get manager name for employee notification
    manager_name = "your manager"
    if employee.manager_l1_id:
        manager_result = await session.execute(
            select(Employee).where(Employee.id == employee.manager_l1_id)
        )
        manager = manager_result.scalar_one_or_none()
        if manager:
            manager_name = f"{manager.first_name} {manager.last_name}"

    # Send notification to employee (Information tab) - NEW requirement
    await create_async_notification(
        session=session,
        recipient_id=employee_id,
        notification_type=NotificationType.READ,
        category=NotificationCategory.COMP_OFF,
        title="Comp-Off Avail Request Submitted",
        message=f"Your comp-off avail request for {credits_requested} credit(s) from {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')} has been submitted for approval to {manager_name}.",
        priority=NotificationPriority.NORMAL,
        reference_type="compoff_avail_request",
        reference_id=avail_request.id,
    )

    # CRITICAL: Commit all notifications to database
    await session.commit()
    print("✅ AVAIL_NOTIFICATION_COMMIT: All avail request notifications committed to database")

    return avail_request


# ------------------------------
# Handle Compoff Avail Approval
# ------------------------------
async def handle_compoff_avail_approval(
    session: AsyncSession,
    approval_request_id: int,
    new_status: ApprovalStatus,
    approver_id: UUID = None,
):
    """
    Handle approval/rejection of compoff avail requests.
    Deducts credits from balance on approval.
    """
    # Validate inputs
    if approver_id:
        approver_id = validate.validate_uuid(approver_id, "Approver ID")
    from src.models.notification import NotificationCategory, NotificationPriority, NotificationType

    # Get approval request
    approval_result = await session.execute(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_request_id)
    )
    approval_request = approval_result.scalar_one_or_none()
    if not approval_request:
        raise ValueError(f"ApprovalRequest {approval_request_id} not found")

    # Get associated compoff avail request
    avail_result = await session.execute(
        select(CompoffAvailRequest).where(
            CompoffAvailRequest.approval_request_id == approval_request_id
        )
    )
    avail_request = avail_result.scalar_one_or_none()
    if not avail_request:
        raise ValueError(f"CompoffAvailRequest for approval {approval_request_id} not found")

    # Get employee details
    employee_result = await session.execute(
        select(Employee).where(Employee.id == approval_request.requester_id)
    )
    employee = employee_result.scalar_one_or_none()
    if not employee:
        raise ValueError(f"Employee {approval_request.requester_id} not found")

    now = datetime.utcnow()

    # Update both approval request and avail request status
    approval_request.status = new_status
    approval_request.updated_at = now

    avail_request.status = new_status.value
    avail_request.updated_at = now
    if approver_id:
        avail_request.approver_id = approver_id
        avail_request.approved_at = now

    if new_status == ApprovalStatus.APPROVED:
        # Deduct credits from balance (FIFO)
        credits_to_deduct = avail_request.credits_requested

        # Get balance records in FIFO order
        balance_result = await session.execute(
            select(CompOffBalance)
            .where(
                and_(
                    CompOffBalance.employee_id == avail_request.employee_id,
                    CompOffBalance.is_active == True,
                    CompOffBalance.is_expired == False,
                    CompOffBalance.credits_available > 0,
                )
            )
            .order_by(CompOffBalance.earned_date.asc())
        )
        balance_records = balance_result.scalars().all()

        for balance in balance_records:
            if credits_to_deduct <= 0:
                break

            if balance.credits_available >= credits_to_deduct:
                # Deduct from this balance
                balance.credits_used += credits_to_deduct
                balance.credits_available -= credits_to_deduct
                credits_to_deduct = Decimal("0.0")
            else:
                # Consume this balance completely
                credits_to_deduct -= balance.credits_available
                balance.credits_used += balance.credits_available
                balance.credits_available = Decimal("0.0")

        if credits_to_deduct > 0:
            raise ValueError(f"Insufficient balance to deduct {credits_to_deduct} credits")

        # Find COMP_OFF leave type (try multiple variations)
        compoff_leave_type = None
        possible_names = [
            "COMP_OFF",
            "Compensatory Off",
            "Comp Off",
            "Comp-Off",
            "Compensatory Leave",
        ]

        for name in possible_names:
            compoff_leave_type_result = await session.execute(
                select(LeaveType).where(LeaveType.name.ilike(f"%{name}%"))
            )
            compoff_leave_type = compoff_leave_type_result.scalar_one_or_none()
            if compoff_leave_type:
                break

        if compoff_leave_type:
            # Create leave application entry
            leave_entry = LeaveApplication(
                employee_id=avail_request.employee_id,
                leave_type_id=compoff_leave_type.id,
                start_date=avail_request.start_date,
                end_date=avail_request.end_date,
                reason=avail_request.reason,
                status=LeaveStatus.APPROVED,
                total_days=float(avail_request.credits_requested),
                working_days=float(avail_request.credits_requested),
                applied_on=now,
                created_at=now,
                updated_at=now,
            )
            session.add(leave_entry)
            print(
                f"✅ Created leave application for comp-off using leave type: {compoff_leave_type.name}"
            )
        else:
            # Log warning if comp-off leave type doesn't exist
            print(
                f"⚠️ No comp-off leave type found (tried: {', '.join(possible_names)}) - skipping leave application creation"
            )

        # Add CO shifts to roster for payable attendance tracking
        await create_co_roster_entries(
            session, avail_request.employee_id, avail_request.start_date, avail_request.end_date
        )

        # Get approver name
        approver_name = "your manager"
        if approver_id:
            approver_result = await session.execute(
                select(Employee).where(Employee.id == approver_id)
            )
            approver = approver_result.scalar_one_or_none()
            if approver:
                approver_name = f"{approver.first_name} {approver.last_name}"

        # Send approval notification to employee (Information tab)
        await create_async_notification(
            session=session,
            recipient_id=avail_request.employee_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Avail Approved",
            message=f"Your comp-off avail request for {avail_request.credits_requested} credit(s) from {avail_request.start_date.strftime('%Y-%m-%d')} to {avail_request.end_date.strftime('%Y-%m-%d')} has been approved by {approver_name}.",
            priority=NotificationPriority.NORMAL,
            reference_type="compoff_avail_request",
            reference_id=avail_request.id,
        )

    elif new_status == ApprovalStatus.REJECTED:
        # Get approver name
        approver_name = "your manager"
        if approver_id:
            approver_result = await session.execute(
                select(Employee).where(Employee.id == approver_id)
            )
            approver = approver_result.scalar_one_or_none()
            if approver:
                approver_name = f"{approver.first_name} {approver.last_name}"

        # Parse rejection reason from request data if available
        rejection_reason = ""
        try:
            request_data = json.loads(approval_request.request_data)
            rejection_reason = request_data.get("approval_comments", "")
            if rejection_reason:
                avail_request.rejection_reason = rejection_reason
        except (json.JSONDecodeError, TypeError):
            pass

        # Send rejection notification to employee (Information tab)
        await create_async_notification(
            session=session,
            recipient_id=avail_request.employee_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.COMP_OFF,
            title="Comp-Off Avail Rejected",
            message=f"Your comp-off avail request for {avail_request.credits_requested} credit(s) from {avail_request.start_date.strftime('%Y-%m-%d')} to {avail_request.end_date.strftime('%Y-%m-%d')} has been rejected by {approver_name}.{' Reason: ' + rejection_reason if rejection_reason else ''}",
            priority=NotificationPriority.NORMAL,
            reference_type="compoff_avail_request",
            reference_id=avail_request.id,
        )

    await session.commit()


# ------------------------------
# Legacy function for backward compatibility
# ------------------------------
async def request_avail_compoff(
    session: AsyncSession, person_id: UUID, start_date: date, end_date: date, reason: str
):
    """Legacy function - redirects to new implementation"""
    # Validate inputs
    person_id = validate.validate_uuid(person_id, "Person ID")
    start_date, end_date = validate.validate_date_range(start_date, end_date)
    validate.validate_required_field(reason, "Reason")
    # Calculate credits based on days (assuming 1 day = 1 credit for legacy compatibility)
    total_days = (end_date - start_date).days + 1
    credits_requested = Decimal(str(total_days))

    return await create_compoff_avail_request(
        session, person_id, start_date, end_date, credits_requested, reason
    )


# ------------------------------
# Handle both types of approval - updated routing function
# ------------------------------
async def handle_approval_status_change(
    session: AsyncSession,
    approval_request_id: int,
    new_status: ApprovalStatus,
    approver_id: UUID = None,
):
    """
    Route approval handling to the correct function based on entity type.
    """
    # Validate inputs
    if approver_id:
        approver_id = validate.validate_uuid(approver_id, "Approver ID")

    print(f"🔧 APPROVAL DEBUG - Starting approval handling for request {approval_request_id}")
    print(f"   New status: {new_status}, Approver: {approver_id}")

    # Get approval request to determine entity type
    approval_result = await session.execute(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_request_id)
    )
    approval_request = approval_result.scalar_one_or_none()
    if not approval_request:
        raise ValueError(f"ApprovalRequest {approval_request_id} not found")

    entity_type = approval_request.entity_type.lower()
    print(f"   Entity type: {entity_type}")

    try:
        if entity_type in ["compoff", "compoff_credit"]:
            print("   🎯 Calling handle_compoff_credit_approval...")
            await handle_compoff_credit_approval(
                session, approval_request_id, new_status, approver_id
            )
            print("   ✅ handle_compoff_credit_approval completed successfully")
        elif entity_type in ["leave", "compoff_avail"]:
            print("   🎯 Calling handle_compoff_avail_approval...")
            await handle_compoff_avail_approval(
                session, approval_request_id, new_status, approver_id
            )
            print("   ✅ handle_compoff_avail_approval completed successfully")
        else:
            raise ValueError(f"Unknown entity type: {entity_type}")

        # Sync notifications: mark any action-required notifications as actioned
        print(f"   🔄 Syncing notifications for approval {approval_request_id}...")
        await mark_approval_notifications_actioned(session, approval_request_id)
        print("   ✅ Notification sync completed")

    except Exception as e:
        print(f"   ❌ Error in approval handler: {str(e)}")
        import traceback

        print(f"   Traceback: {traceback.format_exc()}")
        raise


# ------------------------------
# Legacy auto_generate_compoff for backward compatibility
# ------------------------------
async def auto_generate_compoff(session: AsyncSession, person_id: UUID, punch_in, punch_out):
    """Legacy function - redirects to new implementation"""
    # Validate inputs
    person_id = validate.validate_uuid(person_id, "Person ID")
    # Determine work type - for backward compatibility, assume weekend/WO shift
    is_weekend = punch_in.weekday() >= 5
    work_type = "WEEKEND" if is_weekend else "WO_SHIFT"

    return await auto_generate_compoff_credit_request(
        session, person_id, punch_in, punch_out, work_type
    )


# ------------------------------
# Create CO Roster Entries for Approved Avail Requests
# ------------------------------
async def create_co_roster_entries(
    session: AsyncSession, employee_id: UUID, start_date: date, end_date: date
):
    """
    Create CO (Comp-Off) roster entries for approved comp-off avail requests.
    This ensures CO days appear in attendance reports as payable shifts.
    """
    # Validate inputs
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    start_date, end_date = validate.validate_date_range(start_date, end_date)
    from src.models.roster import RosterEntry, RosterSubmission
    from src.models.shift import Shift

    print(f"🔄 CO_ROSTER_DEBUG: Creating CO roster entries for employee {employee_id}")
    print(f"   Date range: {start_date} to {end_date}")

    # Get the CO shift
    co_shift_result = await session.execute(select(Shift).where(Shift.code == "Comp OFF"))
    co_shift = co_shift_result.scalar_one_or_none()

    if not co_shift:
        print("❌ CO_ROSTER_DEBUG: CO shift not found")
        raise ValueError("CO shift (code: 'Comp OFF') not found in database")

    print(f"✅ CO_ROSTER_DEBUG: Found CO shift - {co_shift.name} (ID: {co_shift.id})")

    # Get or create a system roster submission for CO entries
    system_submission_result = await session.execute(
        select(RosterSubmission).where(
            and_(
                RosterSubmission.title == "System Generated - Comp-Off Entries",
                RosterSubmission.roster_start_date <= start_date,
                RosterSubmission.roster_end_date >= end_date,
            )
        )
    )
    system_submission = system_submission_result.scalar_one_or_none()

    if not system_submission:
        # Create a system submission for this month/period
        import calendar
        from datetime import datetime

        # Create submission for the month covering the CO dates
        month_start = start_date.replace(day=1)
        last_day = calendar.monthrange(start_date.year, start_date.month)[1]
        month_end = start_date.replace(day=last_day)

        print(
            f"🔧 CO_ROSTER_DEBUG: Creating system roster submission for {month_start} to {month_end}"
        )

        system_submission = RosterSubmission(
            title="System Generated - Comp-Off Entries",
            description="Automatically generated roster submission for approved comp-off requests",
            roster_start_date=month_start,
            roster_end_date=month_end,
            status="COMPLETED",  # Mark as completed since we're adding entries directly
            submitted_by_id=employee_id,  # Use the employee as submitter for now
            submitted_at=datetime.utcnow(),
            processed_at=datetime.utcnow(),
            total_rows=0,  # Will be updated
            total_employees=0,  # Will be updated
        )
        session.add(system_submission)
        await session.commit()
        await session.refresh(system_submission)
        print(f"✅ CO_ROSTER_DEBUG: Created system submission - ID: {system_submission.id}")

    # Create roster entries for each day in the CO range
    current_date = start_date
    entries_created = 0

    while current_date <= end_date:
        print(f"📅 CO_ROSTER_DEBUG: Processing date {current_date}")

        # Check if roster entry already exists for this date
        existing_entry_result = await session.execute(
            select(RosterEntry).where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == current_date,
                    RosterEntry.shift_code == "Comp OFF",
                )
            )
        )
        existing_entry = existing_entry_result.scalar_one_or_none()

        if existing_entry:
            print(f"⚠️  CO_ROSTER_DEBUG: Roster entry already exists for {current_date}, skipping")
        else:
            # Create new CO roster entry
            co_entry = RosterEntry(
                roster_submission_id=system_submission.id,
                employee_id=employee_id,
                shift_id=co_shift.id,
                roster_date=current_date,
                shift_code="Comp OFF",
                effective_from=current_date,
                effective_to=current_date,  # CO is for specific dates
                is_processed=True,
                is_week_off=False,
                is_holiday=False,
                is_manual_override=False,
                original_data={
                    "source": "comp_off_approval",
                    "shift_type": "CO",
                    "is_payable": True,
                    "created_by": "system",
                },
            )

            session.add(co_entry)
            entries_created += 1
            print(f"✅ CO_ROSTER_DEBUG: Created CO roster entry for {current_date}")

        current_date += timedelta(days=1)

    # Commit all roster entries
    if entries_created > 0:
        await session.commit()
        print(f"✅ CO_ROSTER_DEBUG: Successfully created {entries_created} CO roster entries")
    else:
        print("ℹ️  CO_ROSTER_DEBUG: No new roster entries needed")

    return entries_created


# ------------------------------
# HR Direct Comp-Off Addition
# ------------------------------
async def hr_direct_add_compoff_credit(
    session: AsyncSession,
    hr_employee_id: UUID,
    target_employee_id: UUID,
    credits: Decimal,
    work_date: Optional[date],
    work_type: str,
    hours_worked: Optional[Decimal],
    reason: str,
) -> CompOffBalance:
    """
    Allow HR to directly add comp-off credits to an employee without approval workflow.
    This bypasses the normal approval process and directly creates a CompOffBalance entry.
    """
    from datetime import timedelta

    from src.models.employee import Employee
    from src.services.audit_service import AuditService
    from src.services.notification_service import NotificationService

    # Validate inputs
    hr_employee_id = validate.validate_uuid(hr_employee_id, "HR Employee ID")
    target_employee_id = validate.validate_uuid(target_employee_id, "Target Employee ID")

    # Verify HR employee has proper permissions
    hr_employee_result = await session.execute(
        select(Employee).where(Employee.id == hr_employee_id)
    )
    hr_employee = hr_employee_result.scalar_one_or_none()
    if not hr_employee:
        raise ValueError("HR employee not found")

    if not hr_employee.is_hr:
        raise ValueError("Only HR employees can directly add comp-off credits")

    # Verify target employee exists
    target_employee_result = await session.execute(
        select(Employee).where(Employee.id == target_employee_id)
    )
    target_employee = target_employee_result.scalar_one_or_none()
    if not target_employee:
        raise ValueError("Target employee not found")

    if not target_employee.is_active:
        raise ValueError("Cannot add comp-off credits to inactive employee")

    # Handle optional work_date - default to today if not provided
    if work_date is None:
        work_date = date.today()

    # Handle optional hours_worked - default based on credits if not provided
    if hours_worked is None:
        hours_worked = Decimal("8.0") if credits == Decimal("1.0") else Decimal("4.0")

    # Calculate expiration date (90 days from work date)
    expires_on = work_date + timedelta(days=90)

    # Create CompOffBalance entry directly
    comp_off_balance = CompOffBalance(
        employee_id=target_employee_id,
        earned_date=date.today(),  # Today's date when HR added it
        work_date=work_date,
        credits_earned=credits,
        credits_used=Decimal("0.0"),
        credits_available=credits,
        hours_worked=hours_worked,
        was_holiday=(work_type == "HOLIDAY"),
        was_weekend=(work_type == "WEEKEND"),
        was_wo_shift=(work_type == "WO_SHIFT"),
        expires_on=expires_on,
        is_expired=False,
        is_active=True,
        source_punch_id=None,  # No punch record for HR-added credits
    )

    session.add(comp_off_balance)
    await session.commit()
    await session.refresh(comp_off_balance)

    # Create audit log
    audit_service = AuditService(session)
    await audit_service.log_action(
        employee_id=hr_employee_id,
        module=ModuleEnum.COMP_OFF,
        action=AuditActionEnum.CREATE,
        resource_type="comp_off_balance",
        resource_id=str(comp_off_balance.id),
        details={
            "target_employee_id": str(target_employee_id),
            "target_employee_name": f"{target_employee.first_name} {target_employee.last_name}",
            "credits_added": float(credits),
            "work_date": work_date.isoformat(),
            "work_type": work_type,
            "hours_worked": float(hours_worked),
            "reason": reason,
            "expires_on": expires_on.isoformat(),
            "action_type": "HR_DIRECT_ADD",
        },
    )

    # Send notification to target employee
    from src.models.notification import NotificationCategory, NotificationPriority, NotificationType

    notification_service = NotificationService(session)
    await notification_service.create_notification(
        recipient_id=target_employee_id,
        notification_type=NotificationType.READ,
        category=NotificationCategory.COMP_OFF,
        title="Comp-Off Credit Added by HR",
        message=f"HR has added {credits} comp-off credit(s) to your account.\n\n"
        f"Details:\n"
        f"- Work Date: {work_date.strftime('%B %d, %Y')}\n"
        f"- Work Type: {work_type.replace('_', ' ').title()}\n"
        f"- Hours Worked: {hours_worked}\n"
        f"- Credits Added: {credits}\n"
        f"- Expiration Date: {expires_on.strftime('%B %d, %Y')}\n"
        f"- Reason: {reason}\n\n"
        f"Added by: {hr_employee.first_name} {hr_employee.last_name}",
        priority=NotificationPriority.NORMAL,
        reference_type="comp_off_balance",
        reference_id=comp_off_balance.id,
        sender_id=hr_employee_id,
        notification_metadata={
            "comp_off_balance_id": str(comp_off_balance.id),
            "credits_added": float(credits),
            "work_date": work_date.isoformat(),
            "expires_on": expires_on.isoformat(),
            "added_by_hr_id": str(hr_employee_id),
            "action_type": "HR_DIRECT_ADD",
        },
    )

    return comp_off_balance
