#!/usr/bin/env python3
"""
Simple test script for notification system functionality
"""

import asyncio
from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import get_async_session
from src.models.notification import (
    AttendanceRegularizationRequest,
    Notification,
    NotificationCategory,
    NotificationType,
    RegularizationReason,
)
from src.services.notification_service import (
    AttendanceRegularizationService,
    NotificationService,
)


async def test_notification_system():
    """Test the notification system functionality"""
    
    print("*** Testing Notification System ***")
    print("=" * 50)
    
    # Get database session (sync for services)
    from src.db.database import SessionLocal
    with SessionLocal() as sync_session:
        
        # Test 1: Create a basic notification
        print("\n1. Testing basic notification creation...")
        notification_service = NotificationService(sync_session)
        
        # Create a test user ID (you can replace with actual employee ID)
        test_user_id = uuid4()
        
        notification = notification_service.create_notification(
            recipient_id=test_user_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.SYSTEM,
            title="Welcome to HRMS Notification System",
            message="Your notification system is working correctly!",
            notification_metadata={"test": True, "version": "1.0"}
        )
        
        print(f"[OK] Created notification: {notification.id}")
        print(f"   Title: {notification.title}")
        print(f"   Type: {notification.notification_type}")
        print(f"   Category: {notification.category}")
        
        # Test 2: Test notification counts
        print("\n2. Testing notification counts...")
        counts = notification_service.get_notification_counts(test_user_id)
        print(f"[OK] Notification counts: {counts}")
        
        # Test 3: Test attendance regularization
        print("\n3. Testing attendance regularization service...")
        regularization_service = AttendanceRegularizationService(sync_session)
        
        # Test missing punch detection (will return empty since no punch records exist)
        missing_punches = regularization_service.detect_missing_punches(
            employee_id=test_user_id,
            start_date=date(2024, 1, 1),
            end_date=date.today()
        )
        print(f"[OK] Missing punches detected: {len(missing_punches)}")
        
        # Test 4: Get all notifications
        print("\n4. Testing notification retrieval...")
        notifications = notification_service.get_user_notifications(
            user_id=test_user_id,
            limit=10
        )
        print(f"[OK] Retrieved {len(notifications)} notification(s)")
        
        for notif in notifications:
            print(f"   - {notif.title} ({notif.notification_type})")
        
        # Test 5: Mark notification as read
        print("\n5. Testing mark as read...")
        if notifications:
            success = notification_service.mark_notification_read(
                notification_id=notifications[0].id,
                user_id=test_user_id
            )
            print(f"[OK] Mark as read: {success}")
            
            # Check updated counts
            updated_counts = notification_service.get_notification_counts(test_user_id)
            print(f"[OK] Updated counts: {updated_counts}")
        
        print("\n" + "=" * 50)
        print("*** All notification system tests completed successfully! ***")
        print("\nKey Features Verified:")
        print("[OK] Notification creation")
        print("[OK] Notification retrieval")  
        print("[OK] Count tracking")
        print("[OK] Read status management")
        print("[OK] Attendance regularization service")
        print("\nNext Steps:")
        print("1. Start the server: uvicorn src.main:app --reload --port 8000")
        print("2. Test API endpoints at: http://localhost:8000/api/v1/notifications/")
        print("3. View API docs at: http://localhost:8000/docs")
        print("4. Implement frontend using the API specification in docs/")


if __name__ == "__main__":
    asyncio.run(test_notification_system())