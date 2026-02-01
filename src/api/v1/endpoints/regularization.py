"""
Regularization API endpoints for attendance regularization workflow.

This module provides RESTful endpoints for:
- Checking eligibility for regularization
- Submitting regularization requests
- Manager approval/rejection workflow
- Viewing regularization history and statistics
"""

from datetime import date, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_hr_manager_user, get_current_user, get_current_manager_user
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.regularization import RegularizationReason, RegularizationRequest, RegularizationStatus
from src.schemas.regularization_schemas import (
    EligibleDateInfo,
    EmployeeInfo,
    HRAllRegularizationsResponse,
    HRRegularizationResponse,
    ManagerPendingApprovalsResponse,
    PendingRegularizationForManager,
    RegularizationApprovalResponse,
    RegularizationEligibilityResponse,
    RegularizationErrorResponse,
    RegularizationHistoryResponse,
    RegularizationQuotaInfo,
    RegularizationRequestCreate,
    RegularizationRequestResponse,
    RegularizationRequestSubmissionResponse,
    RegularizationRequestUpdate,
    RegularizationStatsResponse,
    RegularizationStatusEnum,
    ShiftInfo,
)
from src.services.regularization_service import (
    RegularizationError,
    RegularizationService,
)
from src.utils.response_handler import (
    handle_db_transaction,
)
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/regularization", tags=["Regularization"])


@router.get("/eligibility", response_model=RegularizationEligibilityResponse)
async def check_regularization_eligibility(
    timezone: str | None = Query(None, description="Client timezone (e.g., Asia/Kolkata)"),
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Check employee's eligibility for regularization.

    Returns:
    - List of eligible dates with missing punch fields (last 15 working days)
    - Current quota information for the payroll cycle
    - Business rules and restrictions
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        # Get current date based on client timezone
        current_date = RegularizationService.get_current_app_date(timezone)

        # Get eligible dates
        eligible_dates_raw = await service.get_eligible_dates_for_regularization(
            current_user.id, current_date, timezone
        )

        # Convert to schema format
        eligible_dates = [
            EligibleDateInfo(
                **{k: v for k, v in ed.items() if k != "shift_info"},
                shift_info=ShiftInfo(**ed["shift_info"]) if ed.get("shift_info") else None,
            )
            for ed in eligible_dates_raw
        ]

        # Get quota information
        quota = await service.get_or_create_quota(current_user.id)
        cycle_start, cycle_end = RegularizationService.get_payroll_cycle_dates(
            quota.payroll_cycle_year, quota.payroll_cycle_month
        )

        # Check grace period status
        is_grace_period = RegularizationService.is_grace_period_active(current_date)
        grace_period_end = date(2025, 9, 20) if is_grace_period else None

        # Get pending regularizations count for current cycle
        pending_count = await service.get_pending_regularizations_count(current_user.id, current_date)

        quota_info = RegularizationQuotaInfo(
            payroll_cycle_year=quota.payroll_cycle_year,
            payroll_cycle_month=quota.payroll_cycle_month,
            regularizations_used=quota.regularizations_used,
            regularizations_limit=quota.regularizations_limit,
            regularizations_remaining=quota.regularizations_remaining,
            is_quota_exhausted=quota.is_quota_exhausted if not is_grace_period else False,  # Never exhausted during grace
            cycle_start_date=cycle_start,
            cycle_end_date=cycle_end,
            is_grace_period_active=is_grace_period,
            grace_period_end_date=grace_period_end,
            pending_regularizations=pending_count,
        )

        return RegularizationEligibilityResponse(
            eligible_dates=eligible_dates, quota_info=quota_info, current_date=current_date
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check eligibility: {str(e)}") from e


@router.get("/shift-details/{date}")
async def get_shift_details_for_date(
    date: date,
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get shift details (start time, end time, shift type) for a specific date.

    This endpoint helps auto-populate regularization forms with the correct shift times.
    """
    try:
        # Import here to avoid circular imports
        from src.services.roster_service import RosterService

        # Create roster service instance
        roster_service = RosterService(session)

        # Get the roster entry for this date
        roster_entry = await roster_service.get_employee_current_shift(current_user.id, date)

        if not roster_entry or not roster_entry.shift:
            raise HTTPException(
                status_code=404,
                detail=f"No shift information found for {date}. This date may not be eligible for regularization.",
            )

        shift = roster_entry.shift

        # Calculate shift times
        shift_start_time = shift.start_time

        # For night shifts, end time might be next day
        if shift.is_overnight:
            # End time is on the next day
            shift_end_datetime = datetime.combine(date, shift_start_time) + timedelta(
                hours=shift.duration_hours
            )
            shift_end_time = shift_end_datetime.time()
            is_end_next_day = shift_end_datetime.date() > date
        else:
            # Regular shift within same day
            shift_start_datetime = datetime.combine(date, shift_start_time)
            shift_end_datetime = shift_start_datetime + timedelta(hours=shift.duration_hours)
            shift_end_time = shift_end_datetime.time()
            is_end_next_day = False

        return {
            "date": date,
            "shift_name": shift.name,
            "shift_type": shift.shift_type,
            "shift_code": roster_entry.shift_code,
            "start_time": shift_start_time,
            "end_time": shift_end_time,
            "duration_hours": shift.duration_hours,
            "is_overnight": shift.is_overnight,
            "is_end_next_day": is_end_next_day,
            "suggested_punch_in": shift_start_time,
            "suggested_punch_out": shift_end_time,
        }

    except HTTPException:
        # Let HTTPExceptions propagate unchanged (e.g., 404 errors)
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get shift details: {str(e)}") from e


@router.post("/submit")
@handle_db_transaction(
    commit_transaction=True, success_message="Regularization request submitted successfully"
)
async def submit_regularization_request(
    request_data: RegularizationRequestCreate,
    timezone: str | None = Query(None, description="Client timezone (e.g., Asia/Kolkata)"),
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Submit a new regularization request.

    Validates eligibility, creates approval workflow, and sends notifications.
    """

    # Add validation
    validate.validate_required_field(request_data.regularization_date, "Regularization Date")
    validate.validate_required_field(request_data.reason_code, "Reason Code")
    print("🎯 ENDPOINT_DEBUG: Starting regularization submission endpoint")
    print(
        f"🎯 ENDPOINT_DEBUG: User: {current_user.employee_id}, Date: {request_data.regularization_date}"
    )

    try:
        # Create service instance
        service = RegularizationService(session)

        print("🎯 ENDPOINT_DEBUG: Calling service.submit_regularization_request...")
        # Submit the request (doesn't commit - allows us to continue using session)
        request = await service.submit_regularization_request(
            employee_id=current_user.id,
            regularization_date=request_data.regularization_date,
            reason_code=RegularizationReason(request_data.reason_code.value),
            employee_comment=request_data.employee_comment,
            proposed_punch_in=request_data.proposed_punch_in,
            proposed_punch_out=request_data.proposed_punch_out,
            client_timezone=timezone,
        )
        print("🎯 ENDPOINT_DEBUG: Service call completed successfully!")

        # Get updated quota (session still active)
        print("🎯 ENDPOINT_DEBUG: Getting updated quota...")
        quota = await service.get_or_create_quota(current_user.id)
        print("🎯 ENDPOINT_DEBUG: Quota retrieved successfully")

        # Convert to response format (session still active)
        print("🎯 ENDPOINT_DEBUG: Converting to response format...")
        response_request = await _convert_to_response_format(session, request)
        print("🎯 ENDPOINT_DEBUG: Response conversion completed")

        # Note: Transaction will be committed by @handle_db_transaction decorator

        print("🎯 ENDPOINT_DEBUG: Creating final response...")
        response = RegularizationRequestSubmissionResponse(
            request=response_request,
            message=f"Regularization request submitted successfully for {request_data.regularization_date}. Your manager has been notified.",
            quota_remaining=quota.regularizations_remaining,
        )
        print("🎯 ENDPOINT_DEBUG: Regularization submission completed successfully!")
        return response

    except RegularizationError as e:
        error_response = RegularizationErrorResponse(
            error_code=e.code, message=e.message, details=e.details
        )
        raise HTTPException(status_code=400, detail=error_response.model_dump(mode="json")) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to submit request: {str(e)}") from e


@router.get("/history", response_model=RegularizationHistoryResponse)
async def get_regularization_history(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get employee's regularization history with pagination.
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        offset = (page - 1) * page_size

        requests = await service.get_regularization_history(
            current_user.id, limit=page_size, offset=offset
        )

        # Convert to response format
        response_requests = []
        for req in requests:
            response_req = await _convert_to_response_format(session, req)
            response_requests.append(response_req)

        # For simplicity, assuming we have all records in current page
        # In production, you'd do a separate count query
        total_count = len(response_requests)
        has_next = len(response_requests) == page_size

        return RegularizationHistoryResponse(
            requests=response_requests,
            total_count=total_count,
            page=page,
            page_size=page_size,
            has_next=has_next,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get history: {str(e)}") from e


@router.get("/stats", response_model=RegularizationStatsResponse)
async def get_regularization_stats(
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get regularization statistics for current employee.
    Shows quota usage, recent requests, and cycle information.
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        # Get quota info
        quota = await service.get_or_create_quota(current_user.id)
        cycle_start, cycle_end = RegularizationService.get_payroll_cycle_dates(
            quota.payroll_cycle_year, quota.payroll_cycle_month
        )

        quota_info = RegularizationQuotaInfo(
            payroll_cycle_year=quota.payroll_cycle_year,
            payroll_cycle_month=quota.payroll_cycle_month,
            regularizations_used=quota.regularizations_used,
            regularizations_limit=quota.regularizations_limit,
            regularizations_remaining=quota.regularizations_remaining,
            is_quota_exhausted=quota.is_quota_exhausted,
            cycle_start_date=cycle_start,
            cycle_end_date=cycle_end,
        )

        # Get recent requests
        recent_requests = await service.get_regularization_history(
            current_user.id, limit=5, offset=0
        )

        recent_response = []
        pending_count = 0
        approved_count = 0
        rejected_count = 0

        for req in recent_requests:
            response_req = await _convert_to_response_format(session, req)
            recent_response.append(response_req)

            if req.status.value == "PENDING":
                pending_count += 1
            elif req.status.value == "APPROVED":
                approved_count += 1
            elif req.status.value == "REJECTED":
                rejected_count += 1

        # Get actual quota usage excluding CLIENT_HOLIDAY
        actual_quota_usage = await service.get_actual_quota_usage(current_user.id)

        return RegularizationStatsResponse(
            current_cycle=quota_info,
            total_requests_this_cycle=actual_quota_usage,
            pending_requests=pending_count,
            approved_requests=approved_count,
            rejected_requests=rejected_count,
            recent_requests=recent_response,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}") from e


# Manager endpoints
@router.get("/pending-approvals", response_model=ManagerPendingApprovalsResponse)
async def get_pending_approvals_for_manager(
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get pending regularization requests for manager approval.
    Only accessible by users who are managers (have direct reports).
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        pending_requests = await service.get_pending_approvals(current_user.id)

        pending_response = []
        employee_ids = set()

        for req in pending_requests:
            employee_info = EmployeeInfo(
                id=req.employee.id,
                employee_id=req.employee.employee_id,
                first_name=req.employee.first_name,
                last_name=req.employee.last_name,
                email=req.employee.email,
            )

            days_pending = (date.today() - req.submitted_at.date()).days

            pending_item = PendingRegularizationForManager(
                id=req.id,
                employee=employee_info,
                regularization_date=req.regularization_date,
                reason_code=req.reason_code.value,
                employee_comment=req.employee_comment,
                proposed_punch_in=req.proposed_punch_in,
                proposed_punch_out=req.proposed_punch_out,
                submitted_at=req.submitted_at,
                days_pending=days_pending,
                approval_request_id=req.approval_request_id,
            )

            pending_response.append(pending_item)
            employee_ids.add(req.employee_id)

        return ManagerPendingApprovalsResponse(
            pending_requests=pending_response,
            total_pending=len(pending_response),
            employee_count=len(employee_ids),
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get pending approvals: {str(e)}") from e


@router.post("/{request_id}/action", response_model=RegularizationApprovalResponse)
async def process_regularization_action(
    request_id: UUID,
    action_data: RegularizationRequestUpdate,
    timezone: str | None = Query(None, description="Client timezone (e.g., Asia/Kolkata)"),
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Process manager action on regularization request (approve/reject).
    Requires mandatory decision reason from manager.
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        if action_data.action == "APPROVE":
            request = await service.approve_regularization_request(
                request_id=request_id,
                approver_id=current_user.id,
                decision_reason=action_data.decision_reason,
                approved_punch_in=action_data.approved_punch_in,
                approved_punch_out=action_data.approved_punch_out,
                client_timezone=timezone or "Asia/Kolkata",
            )
            message = "Regularization request approved successfully"

        elif action_data.action == "REJECT":
            request = await service.reject_regularization_request(
                request_id=request_id,
                approver_id=current_user.id,
                decision_reason=action_data.decision_reason,
            )
            message = "Regularization request rejected"

        else:
            raise HTTPException(status_code=400, detail="Invalid action. Must be APPROVE or REJECT")

        # Convert to response format
        response_request = await _convert_to_response_format(session, request)

        return RegularizationApprovalResponse(
            request=response_request, message=message, action_taken=action_data.action
        )

    except RegularizationError as e:
        error_response = RegularizationErrorResponse(
            error_code=e.code, message=e.message, details=e.details
        )
        raise HTTPException(status_code=400, detail=error_response.model_dump(mode="json")) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process action: {str(e)}") from e


@router.get("/{request_id}", response_model=RegularizationRequestResponse)
async def get_regularization_request_details(
    request_id: UUID,
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Get detailed information about a specific regularization request.
    Accessible by the employee who submitted it or their manager.
    """
    try:
        from sqlalchemy import select
        from sqlalchemy.orm import selectinload

        # Get the request with related data
        result = await session.execute(
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.employee),
                selectinload(RegularizationRequest.approver),
            )
            .where(RegularizationRequest.id == request_id)
        )

        request = result.scalar_one_or_none()
        if not request:
            raise HTTPException(status_code=404, detail="Regularization request not found")

        # Check authorization - employee or their manager can view
        if current_user.id not in [request.employee_id, request.approver_id]:
            raise HTTPException(status_code=403, detail="Not authorized to view this request")

        response_request = await _convert_to_response_format(session, request)
        return response_request

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get request details: {str(e)}") from e


@router.post("/{request_id}/revoke")
@handle_db_transaction(
    commit_transaction=True, success_message="Regularization request revoked successfully"
)
async def revoke_regularization_request(
    request_id: UUID,
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    Revoke a regularization request.
    Allows employees to cancel pending requests or rollback approved ones (if benefit not consumed).
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        # Revoke the request
        is_hr = current_user.is_hr or current_user.is_admin
        request = await service.revoke_regularization_request(
            request_id=request_id,
            employee_id=current_user.id,
            is_hr=is_hr
        )

        # Convert to response format
        response_request = await _convert_to_response_format(session, request)

        return response_request

    except RegularizationError as e:
        error_response = RegularizationErrorResponse(
            error_code=e.code, message=e.message, details=e.details
        )
        raise HTTPException(status_code=400, detail=error_response.model_dump(mode="json")) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to revoke request: {str(e)}") from e


# Helper function to convert database model to response schema
async def _convert_to_response_format(
    session: AsyncSession, request: RegularizationRequest
) -> RegularizationRequestResponse:
    """Convert RegularizationRequest model to response schema format"""
    print(f"📄 CONVERT_DEBUG: Starting response format conversion for request {request.id}")

    from sqlalchemy import select

    # Get employee info if not already loaded
    employee_info = None
    print("📄 CONVERT_DEBUG: Checking if employee is already loaded...")
    if hasattr(request, "employee") and request.employee:
        print("📄 CONVERT_DEBUG: Employee already loaded, using existing data")
        employee_info = EmployeeInfo(
            id=request.employee.id,
            employee_id=request.employee.employee_id,
            first_name=request.employee.first_name,
            last_name=request.employee.last_name,
            email=request.employee.email,
        )
    else:
        print("📄 CONVERT_DEBUG: Employee not loaded, fetching from database...")
        # Ensure we're in a proper async context for database access
        try:
            print(f"📄 CONVERT_DEBUG: Attempting database query for employee {request.employee_id}")
            # Fetch employee info
            employee_result = await session.execute(
                select(Employee).where(Employee.id == request.employee_id)
            )
            print("📄 CONVERT_DEBUG: Employee query executed successfully")
            employee = employee_result.scalar_one_or_none()
            print(f"📄 CONVERT_DEBUG: Employee result: {employee is not None}")
            if employee:
                employee_info = EmployeeInfo(
                    id=employee.id,
                    employee_id=employee.employee_id,
                    first_name=employee.first_name,
                    last_name=employee.last_name,
                    email=employee.email,
                )
                print("📄 CONVERT_DEBUG: Employee info created successfully")
        except Exception as e:
            print(f"📄 CONVERT_DEBUG: ERROR fetching employee: {str(e)}")
            # Fallback to None if database access fails
            employee_info = None

    # Get approver info if not already loaded
    approver_info = None
    print("📄 CONVERT_DEBUG: Checking if approver is already loaded...")
    if hasattr(request, "approver") and request.approver:
        print("📄 CONVERT_DEBUG: Approver already loaded, using existing data")
        approver_info = EmployeeInfo(
            id=request.approver.id,
            employee_id=request.approver.employee_id,
            first_name=request.approver.first_name,
            last_name=request.approver.last_name,
            email=request.approver.email,
        )
    else:
        print("📄 CONVERT_DEBUG: Approver not loaded, fetching from database...")
        # Ensure we're in a proper async context for database access
        try:
            print(f"📄 CONVERT_DEBUG: Attempting database query for approver {request.approver_id}")
            # Fetch approver info
            approver_result = await session.execute(
                select(Employee).where(Employee.id == request.approver_id)
            )
            print("📄 CONVERT_DEBUG: Approver query executed successfully")
            approver = approver_result.scalar_one_or_none()
            print(f"📄 CONVERT_DEBUG: Approver result: {approver is not None}")
            if approver:
                approver_info = EmployeeInfo(
                    id=approver.id,
                    employee_id=approver.employee_id,
                    first_name=approver.first_name,
                    last_name=approver.last_name,
                    email=approver.email,
                )
                print("📄 CONVERT_DEBUG: Approver info created successfully")
        except Exception as e:
            print(f"📄 CONVERT_DEBUG: ERROR fetching approver: {str(e)}")
            # Fallback to None if database access fails
            approver_info = None

    print("📄 CONVERT_DEBUG: Creating final response object...")
    response = RegularizationRequestResponse(
        id=request.id,
        employee_id=request.employee_id,
        approver_id=request.approver_id,
        regularization_date=request.regularization_date,
        reason_code=(
            request.reason_code.value
            if hasattr(request.reason_code, "value")
            else str(request.reason_code)
        ),
        employee_comment=request.employee_comment,
        proposed_punch_in=request.proposed_punch_in,
        proposed_punch_out=request.proposed_punch_out,
        status=request.status.value if hasattr(request.status, "value") else str(request.status),
        decision_reason=request.decision_reason,
        approved_punch_in=request.approved_punch_in,
        approved_punch_out=request.approved_punch_out,
        payroll_cycle_year=request.payroll_cycle_year,
        payroll_cycle_month=request.payroll_cycle_month,
        created_at=request.created_at,
        submitted_at=request.submitted_at,
        processed_at=request.processed_at,
        employee=employee_info,
        approver=approver_info,
    )
    print("📄 CONVERT_DEBUG: Response conversion completed successfully!")
    return response


# HR Admin endpoints
@router.get("/hr-admin/all-requests", response_model=HRAllRegularizationsResponse)
async def get_all_regularization_requests_for_hr(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    from_date: date | None = Query(None, description="Filter from this date (inclusive)"),
    to_date: date | None = Query(None, description="Filter to this date (inclusive)"),
    status: RegularizationStatusEnum | None = Query(None, description="Filter by status"),
    employee_email: str | None = Query(None, description="Filter by employee email (partial match)"),
    employee_id: str | None = Query(None, description="Filter by employee ID (partial match)"),
    approver_name: str | None = Query(
        None, description="Filter by approver name - first or last name (partial match)"
    ),
    timezone: str | None = Query(None, description="Client timezone (e.g., Asia/Kolkata)"),
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_manager_user),
):
    """
    Get all regularization requests with filtering and pagination.
    Only accessible by HR Managers (users with both HR and Manager roles).

    Features:
    - Pagination support
    - Date range filtering (from_date, to_date)
    - Status filtering (PENDING, APPROVED, REJECTED, CANCELLED)
    - Employee email filtering (partial match)
    - Employee ID filtering (partial match)
    - Approver name filtering (searches first and last name, partial match)
    - Timezone-aware datetime conversion for date/time fields
    - Default sorting: latest to oldest (by created_at)
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        # Calculate offset for pagination
        offset = (page - 1) * page_size

        # Convert status enum to model enum if provided
        status_filter = None
        if status:
            status_filter = RegularizationStatus[status.value]

        # Call service method with filters
        requests, total_count = await service.get_all_regularization_requests_for_hr(
            current_user=current_user,
            from_date=from_date,
            to_date=to_date,
            status=status_filter,
            employee_email=employee_email,
            employee_id=employee_id,
            approver_name=approver_name,
            limit=page_size,
            offset=offset,
        )

        # Convert timezone for datetime fields if timezone is provided
        import pytz

        client_tz = None
        if timezone:
            try:
                client_tz = pytz.timezone(timezone)
            except Exception:
                # Invalid timezone, use UTC
                client_tz = pytz.UTC

        # Convert to response format
        response_requests = []
        for req in requests:
            # Get employee info
            employee_info = EmployeeInfo(
                id=req.employee.id,
                employee_id=req.employee.employee_id,
                first_name=req.employee.first_name,
                last_name=req.employee.last_name,
                email=req.employee.email,
            )

            # Get approver info
            approver_info = None
            if req.approver:
                approver_info = EmployeeInfo(
                    id=req.approver.id,
                    employee_id=req.approver.employee_id,
                    first_name=req.approver.first_name,
                    last_name=req.approver.last_name,
                    email=req.approver.email,
                )

            # Convert datetime fields to client timezone if provided
            created_at = req.created_at
            submitted_at = req.submitted_at
            processed_at = req.processed_at

            if client_tz and client_tz != pytz.UTC:
                if created_at and created_at.tzinfo is None:
                    created_at = pytz.UTC.localize(created_at).astimezone(client_tz)
                elif created_at:
                    created_at = created_at.astimezone(client_tz)

                if submitted_at and submitted_at.tzinfo is None:
                    submitted_at = pytz.UTC.localize(submitted_at).astimezone(client_tz)
                elif submitted_at:
                    submitted_at = submitted_at.astimezone(client_tz)

                if processed_at:
                    if processed_at.tzinfo is None:
                        processed_at = pytz.UTC.localize(processed_at).astimezone(client_tz)
                    else:
                        processed_at = processed_at.astimezone(client_tz)

            # Get requester info if this is an HR-raised request
            requester_id = None
            requester_info = None
            if req.approval_request:
                requester_id = req.approval_request.requester_id
                # Fetch requester employee info
                if requester_id:
                    requester_result = await session.execute(
                        select(Employee).where(Employee.id == requester_id)
                    )
                    requester = requester_result.scalar_one_or_none()
                    if requester:
                        requester_info = EmployeeInfo(
                            id=requester.id,
                            employee_id=requester.employee_id,
                            first_name=requester.first_name,
                            last_name=requester.last_name,
                            email=requester.email,
                        )

            response_req = HRRegularizationResponse(
                id=req.id,
                employee_id=req.employee_id,
                employee_info=employee_info,
                approver_id=req.approver_id,
                approver_info=approver_info,
                regularization_date=req.regularization_date,
                reason_code=req.reason_code.value if hasattr(req.reason_code, "value") else str(req.reason_code),
                employee_comment=req.employee_comment,
                proposed_punch_in=req.proposed_punch_in,
                proposed_punch_out=req.proposed_punch_out,
                status=req.status.value if hasattr(req.status, "value") else str(req.status),
                decision_reason=req.decision_reason,
                approved_punch_in=req.approved_punch_in,
                approved_punch_out=req.approved_punch_out,
                payroll_cycle_year=req.payroll_cycle_year,
                payroll_cycle_month=req.payroll_cycle_month,
                created_at=created_at,
                submitted_at=submitted_at,
                processed_at=processed_at,
                approval_request_id=req.approval_request_id,
                requester_id=requester_id,
                requester_info=requester_info,
            )
            response_requests.append(response_req)

        # Calculate has_next
        has_next = (offset + page_size) < total_count

        # Build filters applied dictionary
        filters_applied = {
            "from_date": from_date.isoformat() if from_date else None,
            "to_date": to_date.isoformat() if to_date else None,
            "status": status.value if status else None,
            "employee_email": employee_email,
            "employee_id": employee_id,
            "approver_name": approver_name,
            "timezone": timezone,
        }

        return HRAllRegularizationsResponse(
            requests=response_requests,
            total_count=total_count,
            page=page,
            page_size=page_size,
            has_next=has_next,
            filters_applied=filters_applied,
        )

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to get regularization requests: {str(e)}"
        ) from e


@router.post("/hr-admin/{request_id}/action", response_model=RegularizationApprovalResponse)
async def hr_process_regularization_action(
    request_id: UUID,
    action_data: RegularizationRequestUpdate,
    timezone: str | None = Query(None, description="Client timezone (e.g., Asia/Kolkata)"),
    session: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_hr_manager_user),
):
    """
    HR Admin action on regularization request (approve/reject).
    Only accessible by HR Managers (users with both HR and Manager roles).

    Features:
    - HR can approve/reject ANY regularization request (bypasses approver check)
    - Sends in-app notification to employee
    - Sends email to employee with HR approval/rejection details
    - Sends notification emails to ALL HR managers
    - Follows existing approval workflow (updates punch records, quota, approval status)
    - HR user and decision reason are tracked in the notification

    Requirements:
    - Mandatory decision reason from HR user
    - Optional approved punch times (if not provided, uses proposed times)
    """
    try:
        # Create service instance
        service = RegularizationService(session)

        if action_data.action == "APPROVE":
            request = await service.hr_approve_regularization_request(
                request_id=request_id,
                hr_user_id=current_user.id,
                decision_reason=action_data.decision_reason,
                approved_punch_in=action_data.approved_punch_in,
                approved_punch_out=action_data.approved_punch_out,
                client_timezone=timezone or "Asia/Kolkata",
            )
            message = f"Regularization request approved successfully by HR ({current_user.first_name} {current_user.last_name})"

        elif action_data.action == "REJECT":
            request = await service.hr_reject_regularization_request(
                request_id=request_id,
                hr_user_id=current_user.id,
                decision_reason=action_data.decision_reason,
                client_timezone=timezone or "Asia/Kolkata",
            )
            message = f"Regularization request rejected by HR ({current_user.first_name} {current_user.last_name})"

        else:
            raise HTTPException(status_code=400, detail="Invalid action. Must be APPROVE or REJECT")

        # Convert to response format
        response_request = await _convert_to_response_format(session, request)

        return RegularizationApprovalResponse(
            request=response_request, message=message, action_taken=action_data.action
        )

    except RegularizationError as e:
        error_response = RegularizationErrorResponse(
            error_code=e.code, message=e.message, details=e.details
        )
        raise HTTPException(status_code=400, detail=error_response.model_dump(mode="json")) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process HR action: {str(e)}") from e
