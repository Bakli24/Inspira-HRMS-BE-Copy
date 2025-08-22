import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.notification_service import NotificationService
from datetime import datetime
from uuid import uuid4

class TestNotificationService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        return NotificationService(mock_db)
    
    async def test_create_notification_success(self, service, sample_uuid, mock_db):
        # Arrange
        notification_data = {
            "recipient_id": sample_uuid,
            "title": "Test Notification",
            "message": "This is a test notification",
            "type": "INFO",
            "priority": "MEDIUM"
        }
        
        expected_notification = {
            "id": sample_uuid,
            "recipient_id": sample_uuid,
            "title": "Test Notification",
            "is_read": False,
            "created_at": datetime.utcnow()
        }
        
        self.setup_mock_query_result(mock_db, expected_notification)
        
        # Act
        result = await service.create_notification(notification_data)
        
        # Assert
        assert result is not None
        assert result["recipient_id"] == sample_uuid
        assert result["title"] == "Test Notification"
        assert result["is_read"] is False
        mock_db.commit.assert_called_once()

    async def test_send_email_notification(self, service, sample_uuid, mock_db):
        # Arrange
        email_data = {
            "recipient_email": "user@company.com",
            "subject": "Test Email",
            "body": "This is a test email",
            "template": "default"
        }
        
        expected_result = {"status": "sent", "message_id": "msg123"}
        self.setup_mock_query_result(mock_db, expected_result)
        
        # Act
        result = await service.send_email_notification(email_data)
        
        # Assert
        assert result is not None
        assert result["status"] == "sent"

    async def test_send_sms_notification(self, service, sample_uuid, mock_db):
        # Arrange
        sms_data = {
            "recipient_phone": "+1234567890",
            "message": "Test SMS message",
            "priority": "HIGH"
        }
        
        expected_result = {"status": "sent", "sms_id": "sms123"}
        self.setup_mock_query_result(mock_db, expected_result)
        
        # Act
        result = await service.send_sms_notification(sms_data)
        
        # Assert
        assert result is not None
        assert result["status"] == "sent"

    async def test_mark_notification_as_read(self, service, sample_uuid, mock_db):
        # Arrange
        notification_data = {
            "id": sample_uuid,
            "is_read": False,
            "read_at": None
        }
        
        self.setup_mock_query_result(mock_db, notification_data)
        
        # Act
        result = await service.mark_notification_as_read(sample_uuid)
        
        # Assert
        assert result is not None
        mock_db.commit.assert_called_once()

    async def test_get_user_notifications(self, service, sample_uuid, mock_db):
        # Arrange
        notifications = [
            {"id": uuid4(), "title": "Notification 1", "is_read": False},
            {"id": uuid4(), "title": "Notification 2", "is_read": True},
            {"id": uuid4(), "title": "Notification 3", "is_read": False}
        ]
        
        self.setup_mock_query_result(mock_db, notifications)
        
        # Act
        result = await service.get_user_notifications(sample_uuid, unread_only=False)
        
        # Assert
        assert result is not None
        assert len(result) == 3

    async def test_get_unread_notifications_count(self, service, sample_uuid, mock_db):
        # Arrange
        unread_count = 5
        self.setup_mock_query_result(mock_db, unread_count)
        
        # Act
        result = await service.get_unread_notifications_count(sample_uuid)
        
        # Assert
        assert result == 5

    async def test_create_bulk_notifications(self, service, mock_db):
        # Arrange
        recipient_ids = [uuid4(), uuid4(), uuid4()]
        notification_data = {
            "title": "Bulk Notification",
            "message": "This is sent to multiple users",
            "type": "ANNOUNCEMENT"
        }
        
        expected_result = {"created_count": 3}
        self.setup_mock_query_result(mock_db, expected_result)
        
        # Act
        result = await service.create_bulk_notifications(recipient_ids, notification_data)
        
        # Assert
        assert result is not None
        assert result["created_count"] == 3
        mock_db.commit.assert_called_once()

    async def test_schedule_notification(self, service, sample_uuid, mock_db):
        # Arrange
        schedule_data = {
            "recipient_id": sample_uuid,
            "title": "Scheduled Notification",
            "message": "This will be sent later",
            "send_at": datetime.utcnow().replace(hour=10, minute=0)
        }
        
        expected_notification = {
            "id": sample_uuid,
            "status": "scheduled",
            "send_at": schedule_data["send_at"]
        }
        
        self.setup_mock_query_result(mock_db, expected_notification)
        
        # Act
        result = await service.schedule_notification(schedule_data)
        
        # Assert
        assert result is not None
        assert result["status"] == "scheduled"
        mock_db.commit.assert_called_once()

    async def test_delete_notification(self, service, sample_uuid, mock_db):
        # Arrange
        notification_data = {"id": sample_uuid, "recipient_id": sample_uuid}
        self.setup_mock_query_result(mock_db, notification_data)
        
        # Act
        result = await service.delete_notification(sample_uuid, sample_uuid)
        
        # Assert
        assert result is True
        mock_db.commit.assert_called_once()

    async def test_send_notification_invalid_email(self, service):
        # Test invalid email validation
        with pytest.raises(ValueError, match="Invalid email format"):
            await service.send_email_notification({
                "recipient_email": "invalid-email",
                "subject": "Test",
                "body": "Test message"
            })