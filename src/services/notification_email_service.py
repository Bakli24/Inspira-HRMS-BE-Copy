"""Enhanced notification service with email integration"""

import asyncio
import logging
from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.notification import (
    Notification,
    NotificationCategory,
    NotificationPriority,
    NotificationType,
)
from src.services.email_service import EmailService, EmailTemplateService
from src.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class NotificationEmailService(NotificationService):
    """Enhanced notification service that automatically sends email notifications"""

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self.email_service = EmailService()

    async def create_notification_with_email(
        self,
        recipient_id: UUID,
        notification_type: NotificationType,
        category: NotificationCategory,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_text: str | None = None,
        action_url: str | None = None,
        approval_request_id: int | None = None,
        reference_type: str | None = None,
        reference_id: UUID | None = None,
        sender_id: UUID | None = None,
        expires_at: datetime | None = None,
        notification_metadata: dict[str, Any] | None = None,
        tags: list[str] | None = None,
        send_email: bool = True,
        email_template_override: str | None = None,
    ) -> Notification:
        """
        Create a notification and optionally send an email

        Args:
            send_email: Whether to send an email notification (default: True)
            email_template_override: Override the default email template
            All other args same as create_notification
        """
        # Create the in-app notification first
        notification = await self.create_notification(
            recipient_id=recipient_id,
            notification_type=notification_type,
            category=category,
            title=title,
            message=message,
            priority=priority,
            action_text=action_text,
            action_url=action_url,
            approval_request_id=approval_request_id,
            reference_type=reference_type,
            reference_id=reference_id,
            sender_id=sender_id,
            expires_at=expires_at,
            notification_metadata=notification_metadata,
            tags=tags,
        )

        # Send email notification if requested
        if send_email:
            asyncio.create_task(
                self._send_notification_email(
                    notification=notification,
                    template_override=email_template_override,
                )
            )

        return notification

    async def _send_notification_email(
        self,
        notification: Notification,
        template_override: str | None = None,
    ) -> bool:
        """Send email for a notification"""
        try:
            # Get recipient employee details
            from sqlalchemy import select

            recipient_query = select(Employee).where(Employee.id == notification.recipient_id)
            recipient_result = await self.db.execute(recipient_query)
            recipient = recipient_result.scalar_one_or_none()

            if not recipient or not recipient.email:
                logger.warning(
                    f"Recipient {notification.recipient_id} not found or has no email address"
                )
                return False

            # Get sender details if available
            sender = None
            if notification.sender_id:
                sender_query = select(Employee).where(Employee.id == notification.sender_id)
                sender_result = await self.db.execute(sender_query)
                sender = sender_result.scalar_one_or_none()

            # Determine email template
            template_name = template_override or self._get_email_template_for_notification(
                notification
            )

            if not template_name:
                logger.info(
                    f"No email template configured for notification category {notification.category}"
                )
                return False

            # Prepare template data
            template_data = self._prepare_email_template_data(notification, recipient, sender)

            # Send email using workflow email service
            success = await self.email_service.send_workflow_email(
                template_name=template_name,
                to_employee=recipient,
                template_data=template_data,
                manager=sender,
            )

            if success:
                logger.info(
                    f"Email notification sent successfully for notification {notification.id} to {recipient.email}"
                )
            else:
                logger.error(
                    f"Failed to send email notification for notification {notification.id} to {recipient.email}"
                )

            return success

        except Exception as e:
            logger.error(f"Error sending email for notification {notification.id}: {str(e)}")
            return False

    def _get_email_template_for_notification(self, notification: Notification) -> str | None:
        """Map notification categories to email templates"""
        template_mapping = {
            # Existing workflow templates
            NotificationCategory.ATTENDANCE_REGULARIZATION: "notification_attendance_regularization",
            NotificationCategory.COMP_OFF: "notification_comp_off",
            NotificationCategory.LEAVE_APPLICATION: "notification_leave_application",

            # General notification templates
            NotificationCategory.SYSTEM: "notification_system",
            NotificationCategory.HR_ANNOUNCEMENT: "notification_hr_announcement",
            NotificationCategory.SHIFT_MANAGEMENT: "notification_shift_management",
            NotificationCategory.ROSTER_UPDATE: "notification_roster_update",
            NotificationCategory.SHIFT_REMINDER: "notification_shift_reminder",
            NotificationCategory.PERFORMANCE_EVALUATION: "notification_performance",
            NotificationCategory.REIMBURSEMENT: "notification_reimbursement",
        }

        # For action notifications, use action-specific templates
        if notification.notification_type == NotificationType.ACTION:
            return template_mapping.get(notification.category)

        # For read notifications, use general notification template
        return "notification_general"

    def _prepare_email_template_data(
        self, notification: Notification, recipient: Employee, sender: Employee | None
    ) -> dict[str, Any]:
        """Prepare template data for email"""
        template_data = {
            "notification_title": notification.title,
            "notification_message": notification.message,
            "notification_priority": notification.priority.value,
            "notification_category": notification.category.value.replace("_", " ").title(),
            "notification_type": notification.notification_type.value,
            "action_text": notification.action_text or "View Details",
            "action_url": notification.action_url or "#",
            "created_date": notification.created_at.strftime("%B %d, %Y"),
            "created_time": notification.created_at.strftime("%I:%M %p"),
            "expires_at": (
                notification.expires_at.strftime("%B %d, %Y at %I:%M %p")
                if notification.expires_at
                else None
            ),
            "is_urgent": notification.priority in [NotificationPriority.HIGH, NotificationPriority.URGENT],
            "recipient_name": f"{recipient.first_name} {recipient.last_name}".strip(),
            "recipient_first_name": recipient.first_name,
        }

        # Add sender information if available
        if sender:
            template_data.update({
                "sender_name": f"{sender.first_name} {sender.last_name}".strip(),
                "sender_first_name": sender.first_name,
                "sender_email": sender.email,
            })

        # Add metadata if available
        if notification.notification_metadata:
            template_data.update(notification.notification_metadata)

        return template_data

    async def send_bulk_notification_emails(
        self,
        recipient_ids: list[UUID],
        notification_type: NotificationType,
        category: NotificationCategory,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_text: str | None = None,
        action_url: str | None = None,
        sender_id: UUID | None = None,
        expires_at: datetime | None = None,
        notification_metadata: dict[str, Any] | None = None,
        tags: list[str] | None = None,
        send_emails: bool = True,
    ) -> list[Notification]:
        """
        Create notifications for multiple recipients and send emails
        """
        notifications = []

        for recipient_id in recipient_ids:
            try:
                notification = await self.create_notification_with_email(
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
                    notification_metadata=notification_metadata,
                    tags=tags,
                    send_email=send_emails,
                )
                notifications.append(notification)

            except Exception as e:
                logger.error(f"Failed to create notification for recipient {recipient_id}: {str(e)}")

        logger.info(f"Created {len(notifications)} notifications for {len(recipient_ids)} recipients")
        return notifications


# Convenience functions for common notification patterns
async def send_approval_request_notification(
    db: AsyncSession,
    recipient_id: UUID,
    request_type: str,
    requester_name: str,
    request_details: dict[str, Any],
    approval_url: str,
    sender_id: UUID | None = None,
) -> Notification:
    """Send approval request notification with email"""
    service = NotificationEmailService(db)

    return await service.create_notification_with_email(
        recipient_id=recipient_id,
        notification_type=NotificationType.ACTION,
        category=NotificationCategory.ATTENDANCE_REGULARIZATION if "regularization" in request_type.lower()
                 else NotificationCategory.COMP_OFF if "comp" in request_type.lower()
                 else NotificationCategory.LEAVE_APPLICATION,
        title=f"Approval Required: {request_type} from {requester_name}",
        message=f"{requester_name} has submitted a {request_type.lower()} request that requires your approval.",
        priority=NotificationPriority.HIGH,
        action_text="Review & Approve",
        action_url=approval_url,
        sender_id=sender_id,
        notification_metadata=request_details,
        tags=["approval_required", "manager_action", request_type.lower().replace(" ", "_")],
    )


async def send_status_update_notification(
    db: AsyncSession,
    recipient_id: UUID,
    request_type: str,
    status: str,
    manager_name: str,
    comments: str | None = None,
    sender_id: UUID | None = None,
) -> Notification:
    """Send request status update notification with email"""
    service = NotificationEmailService(db)

    status_emoji = "✅" if status.upper() == "APPROVED" else "❌" if status.upper() == "REJECTED" else "📝"

    return await service.create_notification_with_email(
        recipient_id=recipient_id,
        notification_type=NotificationType.READ,
        category=NotificationCategory.ATTENDANCE_REGULARIZATION if "regularization" in request_type.lower()
                 else NotificationCategory.COMP_OFF if "comp" in request_type.lower()
                 else NotificationCategory.LEAVE_APPLICATION,
        title=f"{status_emoji} {request_type} {status.title()}",
        message=f"Your {request_type.lower()} request has been {status.lower()} by {manager_name}." +
                (f" Comments: {comments}" if comments else ""),
        priority=NotificationPriority.NORMAL,
        sender_id=sender_id,
        notification_metadata={
            "request_type": request_type,
            "status": status,
            "manager_name": manager_name,
            "manager_comments": comments,
        },
        tags=[status.lower(), "request_update", request_type.lower().replace(" ", "_")],
    )


async def send_system_announcement(
    db: AsyncSession,
    recipient_ids: list[UUID],
    title: str,
    message: str,
    priority: NotificationPriority = NotificationPriority.NORMAL,
    action_text: str | None = None,
    action_url: str | None = None,
    sender_id: UUID | None = None,
) -> list[Notification]:
    """Send system announcement to multiple users with email"""
    service = NotificationEmailService(db)

    return await service.send_bulk_notification_emails(
        recipient_ids=recipient_ids,
        notification_type=NotificationType.READ,
        category=NotificationCategory.SYSTEM,
        title=title,
        message=message,
        priority=priority,
        action_text=action_text,
        action_url=action_url,
        sender_id=sender_id,
        tags=["system_announcement", "bulk_notification"],
    )