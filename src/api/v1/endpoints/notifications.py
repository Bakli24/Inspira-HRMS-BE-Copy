"""Notification endpoints for workflow and system alerts"""

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.notification import (
    NotificationCategory,
    NotificationPriority,
    NotificationType,
    RegularizationReason,
)
from src.schemas.notification_schemas import (
    AttendanceRegularizationCreateRequest,
    AttendanceRegularizationResponse,
    BulkNotificationMarkRequest,
    BulkNotificationResponse,
    ManagerApprovalRequest,
    MissingPunchResponse,
    NotificationCountResponse,
    NotificationResponse,
    NotificationSearchFilters,
)
from src.services.notification_service import AttendanceRegularizationService, NotificationService

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _get_category_description(category: NotificationCategory) -> str:
    """Get human-readable description for notification category"""
    descriptions = {
        NotificationCategory.ATTENDANCE_REGULARIZATION: "Attendance punch corrections and approvals",
        NotificationCategory.COMP_OFF: "Compensatory off requests and approvals",
        NotificationCategory.LEAVE_APPLICATION: "Leave requests and status updates",
        NotificationCategory.PERFORMANCE_EVALUATION: "Performance reviews and feedback",
        NotificationCategory.REIMBURSEMENT: "Expense reimbursement requests",
        NotificationCategory.SYSTEM: "System notifications and updates",
        NotificationCategory.HR_ANNOUNCEMENT: "HR announcements and policy updates",
        NotificationCategory.SHIFT_MANAGEMENT: "Shift assignments and changes",
        NotificationCategory.ROSTER_UPDATE: "Roster and scheduling updates",
        NotificationCategory.SHIFT_REMINDER: "Upcoming shift reminders",
    }
    return descriptions.get(category, "General notification")


@router.get("/", response_model=list[NotificationResponse])
async def get_notifications(
    notification_type: NotificationType | None = Query(
        None, description="Filter by notification type"
    ),
    category: NotificationCategory | None = Query(None, description="Filter by category"),
    unread_only: bool = Query(False, description="Show only unread notifications"),
    limit: int = Query(50, le=100, description="Maximum number of notifications to return"),
    offset: int = Query(0, ge=0, description="Number of notifications to skip"),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get notifications for the authenticated user"""

    notification_service = NotificationService(session)

    notifications = await notification_service.get_user_notifications(
        user_id=current_user.id,
        notification_type=notification_type,
        category=category,
        unread_only=unread_only,
        limit=limit,
        offset=offset,
    )

    return [
        NotificationResponse(
            id=notif.id,
            notification_type=notif.notification_type,
            category=notif.category,
            priority=notif.priority,
            title=notif.title,
            message=notif.message,
            action_text=notif.action_text,
            action_url=notif.action_url,
            is_read=notif.is_read,
            is_actioned=notif.is_actioned,
            read_at=notif.read_at,
            actioned_at=notif.actioned_at,
            expires_at=notif.expires_at,
            metadata=notif.notification_metadata,
            tags=notif.tags,
            created_at=notif.created_at,
            approval_request_id=notif.approval_request_id,
            reference_type=notif.reference_type,
            reference_id=notif.reference_id,
            sender_id=notif.sender_id,
            recipient_id=notif.recipient_id,
        )
        for notif in notifications
    ]


@router.get("/actions", response_model=list[NotificationResponse])
async def get_action_notifications(
    include_suggestions: bool = Query(
        True, description="Include auto-generated regularization suggestions"
    ),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get pending action notifications for the authenticated user"""

    notification_service = NotificationService(session)
    regularization_service = AttendanceRegularizationService(session)

    # Get existing action notifications
    notifications = await notification_service.get_action_notifications(current_user.id)

    # If requested, auto-generate regularization suggestions
    if include_suggestions:
        try:
            # Generate fresh regularization suggestions (don't persist them)
            suggestion_notifications = (
                await regularization_service.create_regularization_action_notifications(
                    current_user.id
                )
            )

            # Filter out suggestions that might already exist as persisted notifications
            existing_titles = {notif.title for notif in notifications}
            new_suggestions = [
                notif for notif in suggestion_notifications if notif.title not in existing_titles
            ]

            # Add the new suggestions to the list
            notifications.extend(new_suggestions)

        except Exception as e:
            # Don't fail the entire request if suggestions fail
            print(f"Failed to generate regularization suggestions: {e}")

    return [
        NotificationResponse(
            id=notif.id,
            notification_type=notif.notification_type,
            category=notif.category,
            priority=notif.priority,
            title=notif.title,
            message=notif.message,
            action_text=notif.action_text,
            action_url=notif.action_url,
            is_read=notif.is_read,
            is_actioned=notif.is_actioned,
            read_at=notif.read_at,
            actioned_at=notif.actioned_at,
            expires_at=notif.expires_at,
            metadata=notif.notification_metadata,
            tags=notif.tags,
            created_at=notif.created_at,
            approval_request_id=notif.approval_request_id,
            reference_type=notif.reference_type,
            reference_id=notif.reference_id,
            sender_id=notif.sender_id,
            recipient_id=notif.recipient_id,
        )
        for notif in notifications
    ]


@router.get("/counts", response_model=NotificationCountResponse)
async def get_notification_counts(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get notification counts for the authenticated user"""

    notification_service = NotificationService(session)

    counts = await notification_service.get_notification_counts(current_user.id)

    return NotificationCountResponse(**counts)


@router.get("/categories")
async def get_notification_categories(
    current_user: Employee = Depends(get_current_user),
):
    """Get all available notification categories for filtering"""

    categories = []
    for category in NotificationCategory:
        # Convert enum value to human-readable format
        display_name = category.value.replace("_", " ").title()
        categories.append(
            {
                "value": category.value,
                "display_name": display_name,
                "description": _get_category_description(category),
            }
        )

    return {
        "categories": categories,
        "notification_types": [
            {"value": "ACTION", "display_name": "Action Required"},
            {"value": "READ", "display_name": "Information"},
            {"value": "INFO", "display_name": "Alert"},
        ],
        "priorities": [
            {"value": "LOW", "display_name": "Low"},
            {"value": "NORMAL", "display_name": "Normal"},
            {"value": "HIGH", "display_name": "High"},
            {"value": "URGENT", "display_name": "Urgent"},
        ],
    }


@router.get("/counts-by-category")
async def get_notification_counts_by_category(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get notification counts grouped by category for the authenticated user"""

    notification_service = NotificationService(session)

    counts_by_category = await notification_service.get_notification_counts_by_category(
        current_user.id
    )

    return {
        "counts_by_category": counts_by_category,
        "total_unread": sum(counts_by_category.values()),
        "categories": [
            {
                "category": category.value,
                "display_name": category.value.replace("_", " ").title(),
                "unread_count": counts_by_category.get(category.value, 0),
            }
            for category in NotificationCategory
        ],
    }


@router.patch("/{notification_id}/read")
async def mark_notification_read(
    notification_id: UUID,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Mark a notification as read"""

    notification_service = NotificationService(session)

    success = await notification_service.mark_notification_read(notification_id, current_user.id)

    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

    return {"message": "Notification marked as read"}


@router.patch("/{notification_id}/actioned")
async def mark_notification_actioned(
    notification_id: UUID,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Mark an action notification as completed"""

    notification_service = NotificationService(session)

    success = await notification_service.mark_notification_actioned(
        notification_id, current_user.id
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Action notification not found"
        )

    return {"message": "Notification marked as actioned"}


@router.patch("/bulk-mark", response_model=BulkNotificationResponse)
async def bulk_mark_notifications(
    bulk_request: BulkNotificationMarkRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Bulk mark notifications as read and/or actioned"""

    notification_service = NotificationService(session)

    success_count = 0
    failed_ids = []

    for notification_id in bulk_request.notification_ids:
        try:
            if bulk_request.mark_as_read:
                success = await notification_service.mark_notification_read(
                    notification_id, current_user.id
                )
                if not success:
                    failed_ids.append(notification_id)
                    continue

            if bulk_request.mark_as_actioned:
                success = await notification_service.mark_notification_actioned(
                    notification_id, current_user.id
                )
                if not success:
                    failed_ids.append(notification_id)
                    continue

            success_count += 1

        except Exception:
            failed_ids.append(notification_id)

    failed_count = len(failed_ids)
    total_count = len(bulk_request.notification_ids)

    message = f"Successfully processed {success_count} of {total_count} notifications"
    if failed_count > 0:
        message += f", {failed_count} failed"

    return BulkNotificationResponse(
        success_count=success_count,
        failed_count=failed_count,
        failed_ids=failed_ids,
        message=message,
    )


@router.post("/search", response_model=list[NotificationResponse])
async def search_notifications(
    filters: NotificationSearchFilters,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Advanced search notifications with filters"""

    notification_service = NotificationService(session)

    notifications = await notification_service.search_notifications(
        user_id=current_user.id, filters=filters
    )

    return [
        NotificationResponse(
            id=notif.id,
            notification_type=notif.notification_type,
            category=notif.category,
            priority=notif.priority,
            title=notif.title,
            message=notif.message,
            action_text=notif.action_text,
            action_url=notif.action_url,
            is_read=notif.is_read,
            is_actioned=notif.is_actioned,
            read_at=notif.read_at,
            actioned_at=notif.actioned_at,
            expires_at=notif.expires_at,
            metadata=notif.notification_metadata,
            tags=notif.tags,
            created_at=notif.created_at,
            approval_request_id=notif.approval_request_id,
            reference_type=notif.reference_type,
            reference_id=notif.reference_id,
            sender_id=notif.sender_id,
        )
        for notif in notifications
    ]


# Attendance Regularization Endpoints


@router.get("/attendance/missing-punches", response_model=list[MissingPunchResponse])
async def get_missing_punches(
    start_date: date | None = Query(None, description="Start date for checking missing punches"),
    end_date: date | None = Query(None, description="End date for checking missing punches"),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get missing punch records that need regularization"""

    regularization_service = AttendanceRegularizationService(session)

    missing_punches = await regularization_service.detect_missing_punches(
        employee_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
    )

    return [
        MissingPunchResponse(
            date=mp["date"],
            punch_record_id=mp["punch_record_id"],
            missing_types=mp["missing_types"],
            existing_punch_in=mp["existing_punch_in"],
            existing_punch_out=mp["existing_punch_out"],
        )
        for mp in missing_punches
    ]


@router.post("/attendance/regularization-alerts")
async def create_regularization_alerts(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Create action notifications for missing punch regularization"""

    regularization_service = AttendanceRegularizationService(session)

    notifications = await regularization_service.create_regularization_action_notifications(
        current_user.id
    )

    return {
        "message": f"Created {len(notifications)} regularization alert(s)",
        "notification_count": len(notifications),
    }


@router.post("/attendance/regularization", response_model=AttendanceRegularizationResponse)
async def create_regularization_request(
    request: AttendanceRegularizationCreateRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Create an attendance regularization request"""

    regularization_service = AttendanceRegularizationService(session)

    try:
        regularization_request = await regularization_service.create_regularization_request(
            employee_id=current_user.id,
            punch_date=request.punch_date,
            reason=request.reason,
            missing_punch_type=request.missing_punch_type,
            requested_punch_in=request.requested_punch_in,
            requested_punch_out=request.requested_punch_out,
            description=request.description,
            supporting_documents=request.supporting_documents,
        )

        return AttendanceRegularizationResponse(
            id=regularization_request.id,
            employee_id=regularization_request.employee_id,
            punch_date=regularization_request.punch_date,
            reason=regularization_request.reason,
            reason_display=regularization_request.reason_display,
            missing_punch_type=regularization_request.missing_punch_type,
            requested_punch_in=regularization_request.requested_punch_in,
            requested_punch_out=regularization_request.requested_punch_out,
            description=regularization_request.description,
            supporting_documents=regularization_request.supporting_documents,
            status=regularization_request.status,
            manager_id=regularization_request.manager_id,
            manager_comments=regularization_request.manager_comments,
            approved_punch_in=regularization_request.approved_punch_in,
            approved_punch_out=regularization_request.approved_punch_out,
            punch_record_id=regularization_request.punch_record_id,
            created_at=regularization_request.created_at,
            updated_at=regularization_request.updated_at,
            submitted_at=regularization_request.submitted_at,
            processed_at=regularization_request.processed_at,
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/attendance/regularization", response_model=list[AttendanceRegularizationResponse])
async def get_regularization_history(
    limit: int = Query(20, le=100, description="Maximum number of requests to return"),
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get attendance regularization request history for the authenticated user"""

    regularization_service = AttendanceRegularizationService(session)

    requests = await regularization_service.get_employee_regularization_history(
        employee_id=current_user.id,
        limit=limit,
    )

    return [
        AttendanceRegularizationResponse(
            id=req.id,
            employee_id=req.employee_id,
            punch_date=req.punch_date,
            reason=req.reason,
            reason_display=req.reason_display,
            missing_punch_type=req.missing_punch_type,
            requested_punch_in=req.requested_punch_in,
            requested_punch_out=req.requested_punch_out,
            description=req.description,
            supporting_documents=req.supporting_documents,
            status=req.status,
            manager_id=req.manager_id,
            manager_comments=req.manager_comments,
            approved_punch_in=req.approved_punch_in,
            approved_punch_out=req.approved_punch_out,
            punch_record_id=req.punch_record_id,
            created_at=req.created_at,
            updated_at=req.updated_at,
            submitted_at=req.submitted_at,
            processed_at=req.processed_at,
        )
        for req in requests
    ]


# Manager Approval Endpoints


@router.get(
    "/manager/pending-regularizations", response_model=list[AttendanceRegularizationResponse]
)
async def get_pending_regularizations(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Get pending attendance regularization requests for manager approval"""

    regularization_service = AttendanceRegularizationService(session)

    requests = await regularization_service.get_pending_regularization_requests(current_user.id)

    return [
        AttendanceRegularizationResponse(
            id=req.id,
            employee_id=req.employee_id,
            punch_date=req.punch_date,
            reason=req.reason,
            reason_display=req.reason_display,
            missing_punch_type=req.missing_punch_type,
            requested_punch_in=req.requested_punch_in,
            requested_punch_out=req.requested_punch_out,
            description=req.description,
            supporting_documents=req.supporting_documents,
            status=req.status,
            manager_id=req.manager_id,
            manager_comments=req.manager_comments,
            approved_punch_in=req.approved_punch_in,
            approved_punch_out=req.approved_punch_out,
            punch_record_id=req.punch_record_id,
            created_at=req.created_at,
            updated_at=req.updated_at,
            submitted_at=req.submitted_at,
            processed_at=req.processed_at,
        )
        for req in requests
    ]


@router.post("/manager/regularization/{request_id}/approve")
async def approve_regularization(
    request_id: UUID,
    approval_request: ManagerApprovalRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Approve an attendance regularization request"""

    regularization_service = AttendanceRegularizationService(session)

    try:
        request = await regularization_service.approve_regularization_request(
            request_id=request_id,
            manager_id=current_user.id,
            approved_punch_in=approval_request.approved_punch_in,
            approved_punch_out=approval_request.approved_punch_out,
            comments=approval_request.comments,
        )

        return {"message": "Regularization request approved successfully"}

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/manager/regularization/{request_id}/reject")
async def reject_regularization(
    request_id: UUID,
    approval_request: ManagerApprovalRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Reject an attendance regularization request"""

    if not approval_request.comments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Comments are required when rejecting a request",
        )

    regularization_service = AttendanceRegularizationService(session)

    try:
        request = await regularization_service.reject_regularization_request(
            request_id=request_id,
            manager_id=current_user.id,
            comments=approval_request.comments,
        )

        return {"message": "Regularization request rejected"}

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/manager/regularization/{request_id}/request-changes")
async def request_changes_regularization(
    request_id: UUID,
    approval_request: ManagerApprovalRequest,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Request changes to an attendance regularization request"""

    if not approval_request.comments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Comments are required when requesting changes",
        )

    regularization_service = AttendanceRegularizationService(session)

    try:
        request = await regularization_service.request_changes_regularization(
            request_id=request_id,
            manager_id=current_user.id,
            comments=approval_request.comments,
        )

        return {"message": "Changes requested for regularization request"}

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
