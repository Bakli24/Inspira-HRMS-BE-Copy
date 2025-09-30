# Email Notification Integration Guide

## Overview

This guide explains how to integrate email notifications with the existing HRMS notification system. The implementation automatically sends email notifications whenever in-app notifications are created, providing users with immediate email alerts for important updates.

## 🚀 Quick Start

### 1. Use the Enhanced Notification Service

Replace your existing notification creation with the enhanced service:

```python
from src.services.enhanced_notification_service import EnhancedNotificationService

async def your_function(db: AsyncSession):
    # Get the enhanced service
    notification_service = EnhancedNotificationService(db)

    # Send approval request notification (with automatic email)
    await notification_service.notify_approval_request(
        recipient_id=manager_id,
        requester_name="John Doe",
        request_type="Attendance Regularization",
        request_details={"date": "2024-01-15", "reason": "Forgot to punch in"},
        approval_url="/manager/approvals/regularization/123",
        sender_id=employee_id
    )
```

### 2. Common Notification Scenarios

```python
# Attendance regularization request
await notification_service.notify_attendance_regularization(
    manager_id=manager_id,
    employee_name="Jane Smith",
    regularization_date="2024-01-15",
    reason="Personal emergency",
    approval_url="/manager/approvals/regularization/456"
)

# Comp-off request
await notification_service.notify_compoff_request(
    manager_id=manager_id,
    employee_name="Bob Wilson",
    work_date="2024-01-14",
    credits_requested=1.0,
    reason="Weekend work",
    approval_url="/manager/approvals/compoff/789"
)

# System announcement
await notification_service.notify_system_announcement(
    recipient_ids=[user1_id, user2_id, user3_id],
    title="System Maintenance",
    message="System will be down Saturday 2-4 AM",
    priority=NotificationPriority.HIGH
)

# HR announcement
await notification_service.notify_hr_announcement(
    recipient_ids=all_employee_ids,
    title="New Holiday Policy",
    message="Please review the updated holiday policy",
    action_text="Read Policy",
    action_url="/policies/holidays"
)
```

## 📧 Email Templates

The system includes several pre-built email templates:

- `notification_general` - For general notifications
- `notification_system` - For system notifications
- `notification_hr_announcement` - For HR announcements
- `regularization_request_submitted` - For regularization requests
- `compoff_request_submitted` - For comp-off requests
- `compoff_approved` - For comp-off approvals
- `compoff_rejected` - For comp-off rejections

### Custom Email Templates

You can add custom templates by registering them:

```python
from src.services.email_service import EmailTemplateService

EmailTemplateService.register_template(
    "my_custom_template",
    {
        "subject": "Custom: {notification_title}",
        "html_body": """
        <html>
        <body>
            <h2>{notification_title}</h2>
            <p>Hi {recipient_first_name},</p>
            <p>{notification_message}</p>
        </body>
        </html>
        """,
        "text_body": """
        Hi {recipient_first_name},

        {notification_message}

        Best regards,
        HRMS Team
        """
    }
)
```

## 🔧 Integration with Existing Services

### Before (Old Way)
```python
# Old notification creation
notification_service = NotificationService(db)
await notification_service.create_notification(
    recipient_id=user_id,
    notification_type=NotificationType.ACTION,
    category=NotificationCategory.ATTENDANCE_REGULARIZATION,
    title="Approval Required",
    message="Please review the request",
    # ... other params
)
```

### After (New Way with Emails)
```python
# New notification creation with automatic emails
from src.services.enhanced_notification_service import EnhancedNotificationService

notification_service = EnhancedNotificationService(db)
await notification_service.notify_custom(
    recipient_id=user_id,
    notification_type=NotificationType.ACTION,
    category=NotificationCategory.ATTENDANCE_REGULARIZATION,
    title="Approval Required",
    message="Please review the request",
    send_email=True,  # Automatically sends email
    # ... other params
)
```

## 🔐 Configuration

### SMTP Settings

Ensure your environment has the required SMTP configuration:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@company.com
SMTP_PASSWORD=your-app-password
EMAILS_FROM_EMAIL=noreply@company.com
EMAILS_FROM_NAME=HRMS System
```

### Email Toggle

You can disable email sending for specific notifications:

```python
# Create notification without email
await notification_service.notify_custom(
    # ... notification params
    send_email=False  # No email will be sent
)
```

## 🧪 Testing

Run the test script to verify email integration:

```bash
cd /HRMS/Project/Inspira-HRMS-BE
python tests/test_email_notifications.py
```

The test script will:
- ✅ Verify email templates are registered
- ✅ Test notification creation with emails
- ✅ Show sample email content
- ✅ Test all convenience methods

## 📝 Migration Guide

### Step 1: Update Service Imports

Replace existing notification service imports:

```python
# Replace this:
from src.services.notification_service import NotificationService

# With this:
from src.services.enhanced_notification_service import EnhancedNotificationService
```

### Step 2: Update Service Initialization

```python
# Replace this:
notification_service = NotificationService(db)

# With this:
notification_service = EnhancedNotificationService(db)
```

### Step 3: Update Notification Creation

Use the convenience methods or `notify_custom()` instead of `create_notification()`:

```python
# Replace manual notification creation with convenience methods
await notification_service.notify_attendance_regularization(...)
await notification_service.notify_compoff_request(...)
# etc.
```

### Step 4: Test in Development

1. Configure SMTP settings for a test email account
2. Send test notifications to your email
3. Verify email templates render correctly
4. Check both HTML and text versions

## 🎯 Production Deployment

### Checklist

- [ ] SMTP credentials configured
- [ ] Email templates tested
- [ ] Notification services updated
- [ ] Error handling verified
- [ ] Email rate limiting considered
- [ ] Monitoring/logging enabled

### Performance Considerations

- **Async Email Sending**: Emails are sent asynchronously to avoid blocking
- **Error Handling**: Email failures don't affect notification creation
- **Rate Limiting**: Consider SMTP rate limits for bulk notifications
- **Templates**: Email templates are cached for performance

## 🚨 Error Handling

The system gracefully handles email failures:

```python
# If email sending fails, the in-app notification is still created
# Error is logged but doesn't throw exception
try:
    notification = await service.notify_custom(...)
    # Notification always created, email sent in background
except Exception as e:
    # This only catches notification creation errors, not email errors
    logger.error(f"Failed to create notification: {e}")
```

## 📊 Monitoring

Monitor email notification success rates:

```python
import logging

# Enable email service logging
logging.getLogger("src.services.email_service").setLevel(logging.INFO)
logging.getLogger("src.services.notification_email_service").setLevel(logging.INFO)
```

Look for log messages:
- ✅ `Email notification sent successfully`
- ❌ `Failed to send email notification`
- ⚠️ `Recipient has no email address`

## 🔄 Future Enhancements

Potential improvements:
- **Email Preferences**: Allow users to disable email notifications
- **Digest Emails**: Send daily/weekly notification summaries
- **Rich HTML Templates**: More sophisticated email designs
- **Email Analytics**: Track open rates, click rates
- **Alternative Channels**: SMS, push notifications, Slack

## 🆘 Troubleshooting

### Common Issues

**Emails not sending:**
- Check SMTP configuration
- Verify network connectivity
- Check email provider settings (app passwords, 2FA)

**Template errors:**
- Verify template variables match provided data
- Check for missing template parameters
- Validate HTML/text format

**Performance issues:**
- Monitor async email queue
- Check SMTP rate limits
- Consider email batching for bulk sends

**Recipients not receiving emails:**
- Verify email addresses in employee records
- Check spam/junk folders
- Validate SMTP authentication

### Debug Mode

Enable debug logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# This will show detailed SMTP communication
```

---

## 🎉 Summary

Your HRMS now has complete email notification integration! Users will receive both in-app notifications and email alerts for:

- ✅ Approval requests (to managers)
- ✅ Status updates (to employees)
- ✅ System announcements
- ✅ HR announcements
- ✅ Shift reminders
- ✅ Custom notifications

The system is backward-compatible, so existing notification code continues to work while new code can take advantage of automatic email sending.