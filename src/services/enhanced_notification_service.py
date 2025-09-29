"""
Enhanced notification service that integrates with existing HRMS notification system
and automatically sends email notifications
"""

import logging
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.notification import (
    NotificationCategory,
    NotificationPriority,
    NotificationType,
)
from src.services.notification_email_service import (
    NotificationEmailService,
    send_approval_request_notification,
    send_status_update_notification,
    send_system_announcement,
)

logger = logging.getLogger(__name__)


class EnhancedNotificationService:
    """
    Enhanced notification service that provides high-level functions
    for common notification scenarios with automatic email integration
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.notification_email_service = NotificationEmailService(db)

    async def notify_approval_request(
        self,
        recipient_id: UUID,
        requester_name: str,
        request_type: str,  # "Attendance Regularization", "Comp-Off Request", etc.
        request_details: dict[str, Any],
        approval_url: str,
        sender_id: Optional[UUID] = None,
        priority: NotificationPriority = NotificationPriority.HIGH,
        send_email: bool = True,
    ):
        """
        Send approval request notification to manager

        Args:
            recipient_id: Manager's user ID
            requester_name: Name of the employee making the request
            request_type: Type of request (e.g., "Attendance Regularization")
            request_details: Additional details about the request
            approval_url: URL for the manager to review and approve
            sender_id: Optional sender ID (requester)
            priority: Notification priority
            send_email: Whether to send email notification
        """
        return await send_approval_request_notification(
            db=self.db,
            recipient_id=recipient_id,
            request_type=request_type,
            requester_name=requester_name,
            request_details=request_details,
            approval_url=approval_url,
            sender_id=sender_id,
        )

    async def notify_request_status_update(
        self,
        recipient_id: UUID,
        request_type: str,
        status: str,  # "APPROVED", "REJECTED", "PENDING"
        manager_name: str,
        comments: Optional[str] = None,
        sender_id: Optional[UUID] = None,
        send_email: bool = True,
    ):
        """
        Send request status update notification to employee

        Args:
            recipient_id: Employee's user ID
            request_type: Type of request
            status: New status of the request
            manager_name: Name of the manager who made the decision
            comments: Optional comments from manager
            sender_id: Optional sender ID (manager)
            send_email: Whether to send email notification
        """
        return await send_status_update_notification(
            db=self.db,
            recipient_id=recipient_id,
            request_type=request_type,
            status=status,
            manager_name=manager_name,
            comments=comments,
            sender_id=sender_id,
        )

    async def notify_system_announcement(
        self,
        recipient_ids: list[UUID],
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_text: Optional[str] = None,
        action_url: Optional[str] = None,
        sender_id: Optional[UUID] = None,
        send_emails: bool = True,
    ):
        """
        Send system announcement to multiple users

        Args:
            recipient_ids: List of user IDs to notify
            title: Announcement title
            message: Announcement message
            priority: Notification priority
            action_text: Optional action button text
            action_url: Optional action URL
            sender_id: Optional sender ID
            send_emails: Whether to send email notifications
        """
        return await send_system_announcement(
            db=self.db,
            recipient_ids=recipient_ids,
            title=title,
            message=message,
            priority=priority,
            action_text=action_text,
            action_url=action_url,
            sender_id=sender_id,
        )

    async def notify_custom(
        self,
        recipient_id: UUID,
        notification_type: NotificationType,
        category: NotificationCategory,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_text: Optional[str] = None,
        action_url: Optional[str] = None,
        sender_id: Optional[UUID] = None,
        expires_at: Optional[datetime] = None,
        metadata: Optional[dict[str, Any]] = None,
        tags: Optional[list[str]] = None,
        send_email: bool = True,
        email_template_override: Optional[str] = None,
    ):
        """
        Send custom notification with full control over parameters

        Args:
            recipient_id: Recipient user ID
            notification_type: Type of notification (ACTION or READ)
            category: Notification category
            title: Notification title
            message: Notification message
            priority: Notification priority
            action_text: Optional action button text
            action_url: Optional action URL
            sender_id: Optional sender ID
            expires_at: Optional expiration date
            metadata: Optional metadata
            tags: Optional tags
            send_email: Whether to send email notification
            email_template_override: Override default email template
        """
        return await self.notification_email_service.create_notification_with_email(
            recipient_id=recipient_id,
            notification_type=notification_type,
            category=category,
            title=title,
            message=message,
            priority=priority,
            action_text=action_text,
            action_url=action_url,
            sender_id=sender_id,
            expires_at=expires_at,
            notification_metadata=metadata,
            tags=tags,
            send_email=send_email,
            email_template_override=email_template_override,
        )

    async def notify_attendance_regularization(
        self,
        manager_id: UUID,
        employee_name: str,
        regularization_date: str,
        reason: str,
        approval_url: str,
        employee_id: Optional[UUID] = None,
    ):
        """
        Convenience method for attendance regularization notifications

        Args:
            manager_id: Manager's user ID
            employee_name: Employee's name
            regularization_date: Date being regularized
            reason: Reason for regularization
            approval_url: URL for approval
            employee_id: Optional employee ID (sender)
        """
        return await self.notify_approval_request(
            recipient_id=manager_id,
            requester_name=employee_name,
            request_type="Attendance Regularization",
            request_details={
                "regularization_date": regularization_date,
                "reason": reason,
                "employee_name": employee_name,
            },
            approval_url=approval_url,
            sender_id=employee_id,
            priority=NotificationPriority.HIGH,
        )

    async def notify_compoff_request(
        self,
        manager_id: UUID,
        employee_name: str,
        work_date: str,
        credits_requested: float,
        reason: str,
        approval_url: str,
        employee_id: Optional[UUID] = None,
    ):
        """
        Convenience method for comp-off request notifications

        Args:
            manager_id: Manager's user ID
            employee_name: Employee's name
            work_date: Date of work
            credits_requested: Number of credits requested
            reason: Reason for comp-off
            approval_url: URL for approval
            employee_id: Optional employee ID (sender)
        """
        return await self.notify_approval_request(
            recipient_id=manager_id,
            requester_name=employee_name,
            request_type="Comp-Off Request",
            request_details={
                "work_date": work_date,
                "credits_requested": credits_requested,
                "reason": reason,
                "employee_name": employee_name,
            },
            approval_url=approval_url,
            sender_id=employee_id,
            priority=NotificationPriority.HIGH,
        )

    async def notify_shift_reminder(
        self,
        recipient_id: UUID,
        shift_date: str,
        shift_time: str,
        location: str,
        action_url: Optional[str] = None,
    ):
        """
        Send shift reminder notification

        Args:
            recipient_id: Employee's user ID
            shift_date: Date of the shift
            shift_time: Time of the shift
            location: Shift location
            action_url: Optional URL for shift details
        """
        return await self.notify_custom(
            recipient_id=recipient_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.SHIFT_REMINDER,
            title=f"Shift Reminder - {shift_date}",
            message=f"You have a shift scheduled on {shift_date} at {shift_time} in {location}.",
            priority=NotificationPriority.NORMAL,
            action_text="View Shift Details" if action_url else None,
            action_url=action_url,
            metadata={
                "shift_date": shift_date,
                "shift_time": shift_time,
                "location": location,
            },
            tags=["shift", "reminder", "schedule"],
        )

    async def notify_hr_announcement(
        self,
        recipient_ids: list[UUID],
        title: str,
        message: str,
        action_text: Optional[str] = None,
        action_url: Optional[str] = None,
        priority: NotificationPriority = NotificationPriority.NORMAL,
    ):
        """
        Send HR announcement to multiple employees

        Args:
            recipient_ids: List of employee IDs
            title: Announcement title
            message: Announcement message
            action_text: Optional action button text
            action_url: Optional action URL
            priority: Notification priority
        """
        notifications = []
        for recipient_id in recipient_ids:
            notification = await self.notify_custom(
                recipient_id=recipient_id,
                notification_type=NotificationType.READ,
                category=NotificationCategory.HR_ANNOUNCEMENT,
                title=title,
                message=message,
                priority=priority,
                action_text=action_text,
                action_url=action_url,
                tags=["hr", "announcement", "company"],
                email_template_override="notification_hr_announcement",
            )
            notifications.append(notification)

        return notifications


# Convenience function for getting the enhanced service
async def get_enhanced_notification_service(db: AsyncSession) -> EnhancedNotificationService:
    """Get an instance of the enhanced notification service"""
    return EnhancedNotificationService(db)


# Example usage functions for common scenarios
async def example_usage(db: AsyncSession):
    """Example usage of the enhanced notification service"""
    service = await get_enhanced_notification_service(db)

    # Example 1: Attendance regularization request
    await service.notify_attendance_regularization(
        manager_id=UUID("manager-uuid-here"),
        employee_name="John Doe",
        regularization_date="2024-01-15",
        reason="Forgot to punch in",
        approval_url="/manager/approvals/regularization/123",
        employee_id=UUID("employee-uuid-here"),
    )

    # Example 2: Comp-off request
    await service.notify_compoff_request(
        manager_id=UUID("manager-uuid-here"),
        employee_name="Jane Smith",
        work_date="2024-01-14",
        credits_requested=1.0,
        reason="Weekend work",
        approval_url="/manager/approvals/compoff/456",
        employee_id=UUID("employee-uuid-here"),
    )

    # Example 3: System announcement
    await service.notify_system_announcement(
        recipient_ids=[UUID("user1"), UUID("user2"), UUID("user3")],
        title="System Maintenance Scheduled",
        message="The HRMS system will be down for maintenance on Saturday from 2 AM to 4 AM.",
        priority=NotificationPriority.HIGH,
        action_text="View Schedule",
        action_url="/maintenance-schedule",
    )

    # Example 4: HR announcement
    await service.notify_hr_announcement(
        recipient_ids=[UUID("user1"), UUID("user2")],
        title="New Holiday Policy",
        message="We've updated our holiday policy. Please review the changes.",
        action_text="Read Policy",
        action_url="/policies/holidays",
        priority=NotificationPriority.NORMAL,
    )