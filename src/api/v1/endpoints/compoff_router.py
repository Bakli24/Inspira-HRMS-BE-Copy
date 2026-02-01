"""
API endpoints for CompOff workflow system (legacy and new endpoints)
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, aliased

from src.api.v1.dependencies.auth import get_current_user, get_current_manager_user
from src.core.enums import AuditActionEnum, ModuleEnum
from src.db.database import get_async_session
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.compoff import CompOff, CompoffAvailRequest, CompOffBalance, CompoffCreditRequest
from src.models.employee import Employee
from src.models.delegation import Delegation
from src.schemas.compoff_schemas import (  # Legacy schemas; New schemas; HR schemas
    ApprovalStatusUpdate,
    AvailCompOffRequest,
    CompoffAvailRequestCreate,
    CompoffAvailRequestResponse,
    CompoffBalanceResponse,
    CompoffBalanceSummary,
    CompOffCreate,
    CompoffCreditRequestResponse,
    CompoffEligibilityCheck,
    CompoffEligibilityResponse,
    CompoffRequestWithApprover,
    CompoffValidationResult,
    CompOffWorkflowResponse,
    HRCompoffCreditCreate,
    HRCompoffCreditResponse,
    ManagerCompoffRequestFilter,
    ManagerCompoffRequestsResponse,
    CompoffBulkActionRequest,
)
from src.services.audit_service import AuditService
from src.services.compoff_service import (
    auto_generate_compoff,
    calculate_comp_off_credit,
    create_compoff_avail_request,
    get_available_compoff_balance,
    handle_approval_status_change,
    hr_direct_add_compoff_credit,
    request_avail_compoff,
    validate_compoff_avail_request,
)
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/compoff", tags=["Comp-Off Management"])


@router.post("/auto-generate")
@handle_db_transaction(
    commit_transaction=True, success_message="Comp-off auto-generated successfully"
)
@handle_service_errors("Generate comp-off")
async def generate_comp_off(data: CompOffCreate, db: AsyncSession = Depends(get_async_session)):
    # Validate input parameters
    validate.validate_uuid(data.person_id, "Person ID")
    validate.validate_required_field(data.punch_in, "Punch in time")
    validate.validate_required_field(data.punch_out, "Punch out time")

    # Step 1: Allowed grade codes (updated to match service layer)
    eligible_grades = {"M0", "M1", "M2", "M3"}

    # Step 2: Fetch employee with grade
    result = await db.execute(
        select(Employee).where(Employee.id == data.person_id).options(selectinload(Employee.grade))
    )
    employee = result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Step 3: Extract and validate grade
    grade_code = (employee.grade.code or "").upper() if employee.grade else ""

    if grade_code not in eligible_grades:
        print(f"⛔ Skipping Comp-Off for {employee.email} (Grade: {grade_code})")
        raise HTTPException(
            status_code=403, detail=f"Grade '{grade_code}' is not eligible for Comp-Off"
        )

    # Step 4: Proceed with auto-generation
    comp_off_result = await auto_generate_compoff(
        session=db, person_id=data.person_id, punch_in=data.punch_in, punch_out=data.punch_out
    )

    if comp_off_result is None:
        raise HTTPException(status_code=400, detail="Not eligible for Comp-Off")

    return comp_off_result


@router.post("/avail", status_code=201)
@handle_db_transaction(
    commit_transaction=True, success_message="Comp-off leave request submitted successfully"
)
@handle_service_errors("Submit comp-off leave")
async def submit_comp_off_leave(
    data: AvailCompOffRequest, db: AsyncSession = Depends(get_async_session)
):
    # Validate input parameters
    validate.validate_uuid(data.person_id, "Person ID")
    validate.validate_required_field(data.start_date, "Start date")
    validate.validate_required_field(data.end_date, "End date")
    validate.validate_date_range(data.start_date, data.end_date)
    validate.validate_required_field(data.reason, "Reason")

    # ✅ Step 1: Allowed grades
    eligible_grades = {"M0", "M1", "M2", "M3"}

    # ✅ Step 2: Fetch employee and grade
    result = await db.execute(
        select(Employee).where(Employee.id == data.person_id).options(selectinload(Employee.grade))
    )
    employee = result.scalar_one_or_none()

    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")

    grade_code = (employee.grade.code or "").upper() if employee.grade else ""

    if grade_code not in eligible_grades:
        raise HTTPException(
            status_code=403, detail=f"Grade '{grade_code}' is not eligible to avail Comp-Off"
        )

    # ✅ Step 3: Check if Comp-Off entry exists
    from src.models.compoff import CompOff  # Make sure to import this at the top if not already

    compoff_entry = await db.scalar(select(CompOff).where(CompOff.person_id == data.person_id))
    if not compoff_entry:
        raise HTTPException(
            status_code=403, detail="No Comp-Off credit found. You cannot avail leave without it."
        )

    # ✅ Step 4: Proceed to request Comp-Off leave
    try:
        approval_request = await request_avail_compoff(
            session=db,
            person_id=data.person_id,
            start_date=data.start_date,
            end_date=data.end_date,
            reason=data.reason,
        )
        return {"approval_request_id": approval_request.id, "status": approval_request.status}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/test-manual-status-update")
@handle_db_transaction(commit_transaction=True, success_message="Status updated successfully")
@handle_service_errors("Test status update")
async def test_status_update(
    data: ApprovalStatusUpdate, db: AsyncSession = Depends(get_async_session)  # ✅
):
    # Validate input parameters
    validate.validate_positive_number(data.approval_request_id, "Approval request ID")
    validate.validate_required_field(data.new_status, "Status")

    await handle_approval_status_change(
        session=db,
        approval_request_id=data.approval_request_id,
        new_status=ApprovalStatus[data.new_status],
    )
    return {"approval_request_id": data.approval_request_id, "new_status": data.new_status}


# ===== NEW API ENDPOINTS =====

# ===== Balance and Summary Endpoints =====


@router.get("/balance")
@handle_service_errors("Get comp-off balance")
async def get_compoff_balance(
    employee_id: Optional[UUID] = None,
    include_expired: bool = False,
    include_used: bool = False,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get comp-off balance for employee"""
    target_employee_id = employee_id or current_user.id

    # Only allow employees to view their own balance unless they're managers/HR
    if target_employee_id != current_user.id:
        # TODO: Add proper authorization check for managers/HR
        pass

    # Build query conditions
    conditions = [CompOffBalance.employee_id == target_employee_id]

    if not include_expired:
        conditions.append(CompOffBalance.is_expired == False)
    if not include_used:
        conditions.append(CompOffBalance.credits_available > 0)

    # Execute query
    result = await session.execute(
        select(CompOffBalance).where(and_(*conditions)).order_by(desc(CompOffBalance.earned_date))
    )
    balances = result.scalars().all()

    balance_data = [CompoffBalanceResponse.model_validate(balance) for balance in balances]
    return APIResponse.success(data=balance_data, message="Comp-off balance retrieved successfully")


@router.get("/balance/summary")
@handle_service_errors("Get comp-off balance summary")
async def get_compoff_balance_summary(
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get comp-off balance summary for employee"""
    target_employee_id = employee_id or current_user.id

    # Only allow employees to view their own balance unless they're managers/HR
    if target_employee_id != current_user.id:
        # TODO: Add proper authorization check for managers/HR
        pass

    # Get balance summary
    balance_result = await session.execute(
        select(
            func.sum(CompOffBalance.credits_earned).label("total_earned"),
            func.sum(CompOffBalance.credits_used).label("total_used"),
            func.sum(CompOffBalance.credits_available).label("total_available"),
            func.min(CompOffBalance.earned_date).label("oldest_date"),
            func.max(CompOffBalance.earned_date).label("latest_date"),
        ).where(
            and_(CompOffBalance.employee_id == target_employee_id, CompOffBalance.is_active == True)
        )
    )
    summary_row = balance_result.first()

    # Get credits expiring soon (within 7 days)
    from datetime import timedelta

    expiring_result = await session.execute(
        select(func.sum(CompOffBalance.credits_available)).where(
            and_(
                CompOffBalance.employee_id == target_employee_id,
                CompOffBalance.is_active == True,
                CompOffBalance.is_expired == False,
                CompOffBalance.expires_on <= date.today() + timedelta(days=7),
                CompOffBalance.credits_available > 0,
            )
        )
    )
    expiring_credits = expiring_result.scalar() or Decimal("0.0")

    # Get expired credits
    expired_result = await session.execute(
        select(func.sum(CompOffBalance.credits_earned)).where(
            and_(
                CompOffBalance.employee_id == target_employee_id, CompOffBalance.is_expired == True
            )
        )
    )
    expired_credits = expired_result.scalar() or Decimal("0.0")

    # Get pending requests counts
    credit_pending = await session.execute(
        select(func.count(CompoffCreditRequest.id)).where(
            and_(
                CompoffCreditRequest.employee_id == target_employee_id,
                CompoffCreditRequest.status == "PENDING",
            )
        )
    )
    pending_credit_requests = credit_pending.scalar() or 0

    avail_pending = await session.execute(
        select(func.count(CompoffAvailRequest.id)).where(
            and_(
                CompoffAvailRequest.employee_id == target_employee_id,
                CompoffAvailRequest.status == "PENDING",
            )
        )
    )
    pending_avail_requests = avail_pending.scalar() or 0

    summary_data = CompoffBalanceSummary(
        employee_id=target_employee_id,
        total_credits_earned=summary_row.total_earned or Decimal("0.0"),
        total_credits_used=summary_row.total_used or Decimal("0.0"),
        total_credits_available=summary_row.total_available or Decimal("0.0"),
        credits_expiring_soon=expiring_credits,
        credits_expired=expired_credits,
        oldest_credit_date=summary_row.oldest_date,
        latest_credit_date=summary_row.latest_date,
        pending_credit_requests=pending_credit_requests,
        pending_avail_requests=pending_avail_requests,
    )

    return APIResponse.success(
        data=summary_data, message="Comp-off balance summary retrieved successfully"
    )


# ===== Avail Request Endpoints =====


@router.post("/avail/v2")
@handle_db_transaction(
    commit_transaction=True, success_message="Comp-off avail request created successfully"
)
@handle_service_errors("Create avail request v2")
async def create_avail_request_v2(
    request: Request,
    avail_request: CompoffAvailRequestCreate,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Create a new comp-off avail request (v2 with proper validation)"""
    # Validate input parameters
    validate.validate_required_field(avail_request.start_date, "Start date")
    validate.validate_required_field(avail_request.end_date, "End date")
    validate.validate_date_range(avail_request.start_date, avail_request.end_date)
    validate.validate_positive_number(float(avail_request.credits_requested), "Credits requested")
    validate.validate_required_field(avail_request.reason, "Reason")

    created_avail_request = await create_compoff_avail_request(
        session=session,
        employee_id=current_user.id,
        start_date=avail_request.start_date,
        end_date=avail_request.end_date,
        credits_requested=avail_request.credits_requested,
        reason=avail_request.reason,
    )

    # Audit comp-off avail request creation
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.CREATE,
        resource_type="compoff_avail_request",
        resource_id=str(created_avail_request.id),
        module=ModuleEnum.LEAVE_MANAGEMENT,
        request=request,
        details={
            "action": "compoff_avail_request_created",
            "start_date": str(avail_request.start_date),
            "end_date": str(avail_request.end_date),
            "credits_requested": str(avail_request.credits_requested),
            "reason": avail_request.reason,
        },
    )

    return CompoffAvailRequestResponse.model_validate(created_avail_request)


@router.get("/avail/requests")
@handle_service_errors("Get avail requests")
async def get_avail_requests(
    employee_id: Optional[UUID] = None,
    status_filter: Optional[str] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get comp-off avail requests for employee"""
    target_employee_id = employee_id or current_user.id

    # Only allow employees to view their own requests unless they're managers/HR
    if target_employee_id != current_user.id:
        # TODO: Add proper authorization check for managers/HR
        pass

    # Build query conditions
    conditions = [CompoffAvailRequest.employee_id == target_employee_id]

    if status_filter:
        conditions.append(CompoffAvailRequest.status == status_filter.upper())

    # Execute query
    result = await session.execute(
        select(CompoffAvailRequest)
        .where(and_(*conditions))
        .order_by(desc(CompoffAvailRequest.created_at))
    )
    requests = result.scalars().all()

    requests_data = [CompoffAvailRequestResponse.model_validate(req) for req in requests]
    return APIResponse.success(
        data=requests_data, message="Comp-off avail requests retrieved successfully"
    )


# ===== Credit Request Endpoints =====


@router.get("/credit/requests")
@handle_service_errors("Get credit requests")
async def get_credit_requests(
    employee_id: Optional[UUID] = None,
    status_filter: Optional[str] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get comp-off credit requests for employee"""
    target_employee_id = employee_id or current_user.id

    # Only allow employees to view their own requests unless they're managers/HR
    if target_employee_id != current_user.id:
        # TODO: Add proper authorization check for managers/HR
        pass

    # Build query conditions
    conditions = [CompoffCreditRequest.employee_id == target_employee_id]

    if status_filter:
        conditions.append(CompoffCreditRequest.status == status_filter.upper())

    # Execute query
    result = await session.execute(
        select(CompoffCreditRequest)
        .where(and_(*conditions))
        .order_by(desc(CompoffCreditRequest.created_at))
    )
    requests = result.scalars().all()

    requests_data = [CompoffCreditRequestResponse.model_validate(req) for req in requests]
    return APIResponse.success(
        data=requests_data, message="Comp-off credit requests retrieved successfully"
    )


# ===== Validation Endpoints =====


@router.post("/validate/avail")
@handle_service_errors("Validate avail request")
async def validate_avail_request(
    start_date: date,
    end_date: date,
    credits_requested: Decimal,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Validate comp-off avail request before submission"""
    # Validate input parameters
    validate.validate_required_field(start_date, "Start date")
    validate.validate_required_field(end_date, "End date")
    validate.validate_date_range(start_date, end_date)
    validate.validate_positive_number(float(credits_requested), "Credits requested")

    target_employee_id = employee_id or current_user.id

    # Only allow employees to validate their own requests unless they're managers/HR
    if target_employee_id != current_user.id:
        # TODO: Add proper authorization check for managers/HR
        pass

    is_valid, errors, warnings = await validate_compoff_avail_request(
        session, target_employee_id, start_date, end_date, credits_requested
    )

    # Get available balance
    available_balance, balance_records = await get_available_compoff_balance(
        session, target_employee_id
    )

    # Get earliest earned date
    earliest_earned_date = None
    expiry_info = None
    if balance_records:
        earliest_earned_date = min(record.earned_date for record in balance_records)
        # Find records expiring soon
        from datetime import timedelta

        expiring_soon = [
            record for record in balance_records if (record.expires_on - date.today()).days <= 7
        ]
        if expiring_soon:
            expiry_info = f"{len(expiring_soon)} credits expire within 7 days"

    validation_result = CompoffValidationResult(
        is_valid=is_valid,
        errors=errors,
        warnings=warnings,
        available_balance=available_balance,
        earliest_earned_date=earliest_earned_date,
        expiry_details=expiry_info,
    )

    return APIResponse.success(
        data=validation_result, message="Comp-off avail request validation completed"
    )


@router.post("/validate/eligibility")
@handle_service_errors("Validate comp-off eligibility")
async def validate_compoff_eligibility(
    check: CompoffEligibilityCheck,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Check if work qualifies for comp-off credits"""
    # Validate input parameters
    validate.validate_uuid(check.employee_id, "Employee ID")
    validate.validate_required_field(check.work_date, "Work date")
    validate.validate_positive_number(float(check.hours_worked), "Hours worked")
    validate.validate_required_field(check.work_type, "Work type")

    # Only allow employees to check their own eligibility unless they're managers/HR
    if check.employee_id != current_user.id:
        # TODO: Add proper authorization check for managers/HR
        pass

    # Calculate credit amount
    hours_worked_float = float(check.hours_worked)
    credit_amount = calculate_comp_off_credit(hours_worked_float)

    # Check eligibility
    is_eligible = credit_amount > 0 and check.work_type != "REGULAR"

    reasons = []
    if hours_worked_float < 4:
        reasons.append("Must work at least 4 hours to earn comp-off credits")
    if check.work_type == "REGULAR":
        reasons.append("Must work on weekend, holiday, or WO shift to earn comp-off credits")

    # Check for existing credit request
    existing_request = await session.execute(
        select(CompoffCreditRequest).where(
            and_(
                CompoffCreditRequest.employee_id == check.employee_id,
                CompoffCreditRequest.work_date == check.work_date,
            )
        )
    )
    existing = existing_request.scalar_one_or_none()

    if existing:
        reasons.append(f"Credit request already exists for {check.work_date}")

    if is_eligible and not reasons:
        reasons.append(f"Eligible for {credit_amount} comp-off credit(s)")

    eligibility_result = CompoffEligibilityResponse(
        is_eligible=is_eligible and not existing,
        credit_amount=Decimal(str(credit_amount)),
        work_type=check.work_type,
        reasons=reasons,
        existing_credit_request=existing.id if existing else None,
    )

    return APIResponse.success(
        data=eligibility_result, message="Comp-off eligibility check completed"
    )


# ===== HR Direct Comp-Off Addition =====


@router.post("/hr/add-credit")
@handle_service_errors("HR add comp-off credit")
async def hr_add_compoff_credit(
    request_data: HRCompoffCreditCreate,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Allow HR employees to directly add comp-off credits to an employee without approval workflow.
    This endpoint:
    1. Verifies that the current user is HR
    2. Creates a CompOffBalance entry directly (no approval needed)
    3. Logs the action for audit purposes
    4. Sends a notification to the target employee
    """
    # Verify HR permissions
    if not current_user.is_hr:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR employees can directly add comp-off credits",
        )

    try:
        # Call the service function
        comp_off_balance = await hr_direct_add_compoff_credit(
            session=session,
            hr_employee_id=current_user.id,
            target_employee_id=request_data.employee_id,
            credits=request_data.credits,
            work_date=request_data.work_date,  # Now optional
            work_type=request_data.work_type.value,
            hours_worked=request_data.hours_worked,  # Now optional
            reason=request_data.reason,
        )

        # Get target employee details for response
        target_employee_result = await session.execute(
            select(Employee).where(Employee.id == request_data.employee_id)
        )
        target_employee = target_employee_result.scalar_one()

        # Create response
        response_data = HRCompoffCreditResponse(
            id=comp_off_balance.id,
            employee_id=comp_off_balance.employee_id,
            employee_name=f"{target_employee.first_name} {target_employee.last_name}",
            credits_added=comp_off_balance.credits_earned,
            work_date=comp_off_balance.work_date,
            work_type=request_data.work_type.value,
            hours_worked=comp_off_balance.hours_worked,
            reason=request_data.reason,
            expires_on=comp_off_balance.expires_on,
            added_by_hr_id=current_user.id,
            added_by_hr_name=f"{current_user.first_name} {current_user.last_name}",
            created_at=comp_off_balance.created_at,
        )

        return APIResponse.success(
            data=response_data,
            message=f"Successfully added {request_data.credits} comp-off credit(s) to {target_employee.first_name} {target_employee.last_name}",
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add comp-off credit: {str(e)}",
        )


# ===== Manager Request Tracking Endpoints =====


@router.get("/manager/requests", response_model=ManagerCompoffRequestsResponse)
@handle_service_errors("Get manager comp-off requests")
async def get_manager_compoff_requests(
    approver_id: Optional[UUID] = None,
    status: Optional[str] = None,
    employee_name: Optional[str] = None,
    request_type: Optional[str] = "ALL",
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = 50,
    offset: int = 0,
    current_user: Employee = Depends(get_current_manager_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Get comp-off requests (both credit and avail) with approver filtering for managers.

    This endpoint allows managers to track comp-off requests with various filters:
    - Filter by approver employee ID (exact match)
    - Filter by request status
    - Filter by employee name
    - Filter by request type (CREDIT, AVAIL, or ALL)
    - Filter by date range

    DEFAULT BEHAVIOR: When no approver_id is provided, automatically filters by current user's ID
    to show requests they have approved or need to approve.

    Returns both credit and avail requests with approver information.
    """

    # Default behavior: If no approver_id is provided, use current user's ID
    # This shows requests that the current user has approved or needs to approve
    # For HR/Admin, we don't apply this default filter so they see everything
    is_hr_admin = current_user.is_hr or current_user.is_admin
    effective_approver_id = approver_id
    if effective_approver_id is None and not is_hr_admin:
        effective_approver_id = current_user.id

    # Build filters
    filters = ManagerCompoffRequestFilter(
        approver_id=effective_approver_id,
        status=status,
        employee_name=employee_name,
        request_type=request_type or "ALL",
        date_from=date_from,
        date_to=date_to,
        limit=min(limit, 200),  # Cap at 200
        offset=max(offset, 0)   # Ensure non-negative
    )

    # Prepare aliases for approver and manager names

    # Prepare aliases for approver and manager names
    Approver = aliased(Employee)
    Manager = aliased(Employee)

    # Fetch total counts first
    total_credit_count = 0
    total_avail_count = 0

    credit_requests = []
    avail_requests = []

    # Fetch credit requests if requested
    if filters.request_type in ["CREDIT", "ALL"]:
        credit_query = select(
            CompoffCreditRequest,
            Employee.first_name.label("emp_first_name"),
            Employee.last_name.label("emp_last_name"),
            Employee.employee_id.label("emp_id_display"),
            Employee.id.label("emp_id"),
            Employee.manager_l1_id.label("emp_manager_id"),
            ApprovalRequest.request_data.label("request_data"),
            Approver.first_name.label("approver_first_name"),
            Approver.last_name.label("approver_last_name"),
            Manager.first_name.label("mgr_first_name"),
            Manager.last_name.label("mgr_last_name")
        ).join(
            Employee, CompoffCreditRequest.employee_id == Employee.id
        ).join(
            ApprovalRequest, CompoffCreditRequest.approval_request_id == ApprovalRequest.id, isouter=True
        ).join(
            Approver, CompoffCreditRequest.approver_id == Approver.id, isouter=True
        ).join(
            Manager, Employee.manager_l1_id == Manager.id, isouter=True
        )

        credit_conditions = []
        if filters.status:
            credit_conditions.append(CompoffCreditRequest.status == filters.status.upper())

        if filters.employee_name:
            credit_conditions.append(
                func.concat(Employee.first_name, ' ', Employee.last_name).ilike(f"%{filters.employee_name}%")
            )

        if filters.approver_id:
            current_time = datetime.utcnow()
            
            # Subquery to find who is acting as a delegate for the current user (I am the manager)
            delegate_subquery = select(Delegation.delegate_id).where(
                and_(
                    Delegation.delegator_id == filters.approver_id,
                    Delegation.module == ModuleEnum.COMP_OFF,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )

            # Subquery to find who the current user is delegating for (I am the delegate)
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == filters.approver_id,
                    Delegation.module == ModuleEnum.COMP_OFF,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
            
            credit_conditions.append(
                or_(
                    CompoffCreditRequest.approver_id == filters.approver_id,
                    CompoffCreditRequest.approver_id.in_(delegate_subquery),
                    and_(
                        CompoffCreditRequest.status == "PENDING",
                        or_(
                            Employee.manager_l1_id == filters.approver_id,
                            Employee.manager_l1_id.in_(delegator_subquery)
                        )
                    )
                )
            )

        if filters.date_from:
            credit_conditions.append(CompoffCreditRequest.created_at >= filters.date_from)
        if filters.date_to:
            end_date = datetime.combine(filters.date_to, datetime.max.time()).replace(tzinfo=timezone.utc)
            credit_conditions.append(CompoffCreditRequest.created_at <= end_date)

        if credit_conditions:
            credit_query = credit_query.where(and_(*credit_conditions))

        # Get total count before limit/offset
        count_query = select(func.count()).select_from(credit_query.subquery())
        count_result = await session.execute(count_query)
        total_credit_count = count_result.scalar() or 0

        credit_query = credit_query.order_by(desc(CompoffCreditRequest.created_at))
        credit_query = credit_query.limit(filters.limit).offset(filters.offset)

        credit_result = await session.execute(credit_query)
        credit_data = credit_result.all()

        for row in credit_data:
            req = row[0]
            
            # Determine approver name
            approver_name = None
            if row.approver_first_name:
                approver_name = f"{row.approver_first_name} {row.approver_last_name}"
            elif req.status == "PENDING" and row.mgr_first_name:
                approver_name = f"{row.mgr_first_name} {row.mgr_last_name}"

            credit_requests.append(CompoffRequestWithApprover(
                request_id=req.id,
                request_type="CREDIT",
                employee_id=row.emp_id,
                employee_name=f"{row.emp_first_name} {row.emp_last_name}",
                employee_id_display=row.emp_id_display,
                status=req.status,
                created_at=req.created_at,
                approval_request_id=req.approval_request_id,
                work_date=req.work_date,
                hours_worked=float(req.hours_worked) if req.hours_worked else None,
                credit_amount=float(req.credit_amount) if req.credit_amount else None,
                work_type=req.work_type,
                reason=req.reason,
                approver_id=req.approver_id,
                approver_name=approver_name,
                approved_at=req.approved_at,
                rejection_reason=req.rejection_reason,
                updated_at=req.updated_at,
                request_data=str(row.request_data) if row.request_data else None
            ))

    # Fetch avail requests if requested
    if filters.request_type in ["AVAIL", "ALL"]:
        avail_query = select(
            CompoffAvailRequest,
            Employee.first_name.label("emp_first_name"),
            Employee.last_name.label("emp_last_name"),
            Employee.employee_id.label("emp_id_display"),
            Employee.id.label("emp_id"),
            Employee.manager_l1_id.label("emp_manager_id"),
            ApprovalRequest.request_data.label("request_data"),
            Approver.first_name.label("approver_first_name"),
            Approver.last_name.label("approver_last_name"),
            Manager.first_name.label("mgr_first_name"),
            Manager.last_name.label("mgr_last_name")
        ).join(
            Employee, CompoffAvailRequest.employee_id == Employee.id
        ).join(
            ApprovalRequest, CompoffAvailRequest.approval_request_id == ApprovalRequest.id, isouter=True
        ).join(
            Approver, CompoffAvailRequest.approver_id == Approver.id, isouter=True
        ).join(
            Manager, Employee.manager_l1_id == Manager.id, isouter=True
        )

        avail_conditions = []
        if filters.status:
            avail_conditions.append(CompoffAvailRequest.status == filters.status.upper())

        if filters.employee_name:
            avail_conditions.append(
                func.concat(Employee.first_name, ' ', Employee.last_name).ilike(f"%{filters.employee_name}%")
            )

        if filters.approver_id:
            current_time = datetime.utcnow()
            
            # Subquery to find who is acting as a delegate for the current user (I am the manager)
            delegate_subquery = select(Delegation.delegate_id).where(
                and_(
                    Delegation.delegator_id == filters.approver_id,
                    Delegation.module == ModuleEnum.COMP_OFF,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )

            # Subquery to find who the current user is delegating for (I am the delegate)
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == filters.approver_id,
                    Delegation.module == ModuleEnum.COMP_OFF,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )

            avail_conditions.append(
                or_(
                    CompoffAvailRequest.approver_id == filters.approver_id,
                    CompoffAvailRequest.approver_id.in_(delegate_subquery),
                    and_(
                        CompoffAvailRequest.status == "PENDING",
                        or_(
                            Employee.manager_l1_id == filters.approver_id,
                            Employee.manager_l1_id.in_(delegator_subquery)
                        )
                    )
                )
            )

        if filters.date_from:
            avail_conditions.append(CompoffAvailRequest.created_at >= filters.date_from)
        if filters.date_to:
            end_date = datetime.combine(filters.date_to, datetime.max.time()).replace(tzinfo=timezone.utc)
            avail_conditions.append(CompoffAvailRequest.created_at <= end_date)

        if avail_conditions:
            avail_query = avail_query.where(and_(*avail_conditions))

        # Get total count before limit/offset
        count_query = select(func.count()).select_from(avail_query.subquery())
        count_result = await session.execute(count_query)
        total_avail_count = count_result.scalar() or 0

        avail_query = avail_query.order_by(desc(CompoffAvailRequest.created_at))
        avail_query = avail_query.limit(filters.limit).offset(filters.offset)

        avail_result = await session.execute(avail_query)
        avail_data = avail_result.all()

        for row in avail_data:
            req = row[0]
            
            # Determine approver name
            approver_name = None
            if row.approver_first_name:
                approver_name = f"{row.approver_first_name} {row.approver_last_name}"
            elif req.status == "PENDING" and row.mgr_first_name:
                approver_name = f"{row.mgr_first_name} {row.mgr_last_name}"

            total_days = (req.end_date - req.start_date).days + 1

            avail_requests.append(CompoffRequestWithApprover(
                request_id=req.id,
                request_type="AVAIL",
                employee_id=row.emp_id,
                employee_name=f"{row.emp_first_name} {row.emp_last_name}",
                employee_id_display=row.emp_id_display,
                status=req.status,
                created_at=req.created_at,
                approval_request_id=req.approval_request_id,
                start_date=req.start_date,
                end_date=req.end_date,
                credits_requested=float(req.credits_requested) if req.credits_requested else None,
                total_days=total_days,
                reason=req.reason,
                approver_id=req.approver_id,
                approver_name=approver_name,
                approved_at=req.approved_at,
                rejection_reason=req.rejection_reason,
                updated_at=req.updated_at,
                request_data=str(row.request_data) if row.request_data else None
            ))

    # Combine and sort all requests by creation date
    combined_requests = credit_requests + avail_requests
    combined_requests.sort(key=lambda x: x.created_at, reverse=True)

    # Create summary
    summary = {
        "total_requests": total_credit_count + total_avail_count,
        "pending_requests": len([r for r in combined_requests if r.status == "PENDING"]), # This is only for the current page
        "approved_requests": len([r for r in combined_requests if r.status == "APPROVED"]),
        "rejected_requests": len([r for r in combined_requests if r.status == "REJECTED"]),
        "credit_requests_count": total_credit_count,
        "avail_requests_count": total_avail_count
    }

    return ManagerCompoffRequestsResponse(
        total_count=total_credit_count + total_avail_count,
        credit_requests=credit_requests,
        avail_requests=avail_requests,
        combined_requests=combined_requests,
        summary=summary
    )


@router.post("/manager/bulk-action")
@handle_db_transaction(
    commit_transaction=True, success_message="Bulk actions processed successfully"
)
@handle_service_errors("Process bulk action")
async def bulk_process_compoff_requests(
    data: CompoffBulkActionRequest,
    current_user: Employee = Depends(get_current_manager_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Process multiple comp-off requests (approve/reject) in bulk.
    Includes security checks to ensure the approver has authority (direct or delegated).
    """
    import json
    results = []
    # Map ApprovalStatusEnum (uppercase) to ApprovalStatus (lowercase values used in database)
    try:
        if data.status.value.upper() == "APPROVED":
            new_status_enum = ApprovalStatus.APPROVED
        elif data.status.value.upper() == "REJECTED":
            new_status_enum = ApprovalStatus.REJECTED
        else:
            new_status_enum = ApprovalStatus(data.status.value.lower())
    except (ValueError, KeyError):
        raise ValueError(f"Invalid status: {data.status.value}")

    # For non-HR/Admins, we need to check if they have permission to approve these specific requests
    is_hr_admin = current_user.is_hr or current_user.is_admin
    authorized_delegator_ids = []
    
    if not is_hr_admin:
        current_time = datetime.utcnow()
        delegation_query = select(Delegation.delegator_id).where(
            and_(
                Delegation.delegate_id == current_user.id,
                Delegation.module == ModuleEnum.COMP_OFF,
                Delegation.is_active == True,
                Delegation.start_date <= current_time,
                or_(
                    Delegation.end_date.is_(None),
                    Delegation.end_date >= current_time
                )
            )
        )
        delegation_result = await session.execute(delegation_query)
        authorized_delegator_ids = delegation_result.scalars().all()

    for approval_id in data.approval_request_ids:
        try:
            # Get the approval request and its associated data
            result = await session.execute(
                select(ApprovalRequest, Employee.manager_l1_id)
                .join(Employee, ApprovalRequest.requester_id == Employee.id)
                .where(ApprovalRequest.id == approval_id)
            )
            row = result.first()
            if not row:
                results.append({"approval_id": approval_id, "status": "error", "message": "Request not found"})
                continue
                
            approval_req = row[0]
            requester_manager_id = row[1]
            
            # Security check: Does this user have authority?
            if not is_hr_admin:
                can_approve = (
                    requester_manager_id == current_user.id or 
                    requester_manager_id in authorized_delegator_ids
                )
                if not can_approve:
                    results.append({"approval_id": approval_id, "status": "error", "message": "Unauthorized: Not the direct manager or authorized delegate"})
                    continue

            # Update comments in the approval request data so the service can pick it up
            if data.reason:
                try:
                    request_data_dict = (
                        json.loads(approval_req.request_data)
                        if approval_req.request_data
                        else {}
                    )
                except (json.JSONDecodeError, TypeError):
                    request_data_dict = {}

                request_data_dict["approval_comments"] = data.reason
                request_data_dict["approved_by"] = str(current_user.id)
                approval_req.request_data = json.dumps(request_data_dict)
                await session.flush()

            # Process the status change using existing service logic
            await handle_approval_status_change(
                session=session,
                approval_request_id=approval_id,
                new_status=new_status_enum,
                approver_id=current_user.id,
            )

            results.append({"approval_id": approval_id, "status": "success"})
        except Exception as e:
            print(f"Error processing bulk approval {approval_id}: {str(e)}")
            results.append({"approval_id": approval_id, "status": "error", "message": str(e)})

    return {"results": results, "processed_count": len(results)}
