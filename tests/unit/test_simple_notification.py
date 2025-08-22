#!/usr/bin/env python3
"""
Simple test to check if notifications contain manager names
"""

import asyncio
from datetime import datetime
from sqlalchemy import text
from src.db.database import AsyncSessionLocal

async def test_simple_notification():
    """Test notifications contain manager names"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Notification Messages")
            print("=" * 50)
            
            # Get recent notifications for IEIPL2708
            result = await session.execute(
                text("""
                    SELECT 
                        n.title,
                        n.message,
                        n.notification_type,
                        n.created_at
                    FROM notifications n
                    JOIN employees e ON n.recipient_id = e.id
                    WHERE e.employee_id = 'IEIPL2708'
                    ORDER BY n.created_at DESC
                    LIMIT 5
                """)
            )
            notifications = result.fetchall()
            
            print(f"📧 Found {len(notifications)} notifications for IEIPL2708:")
            print()
            
            for i, notification in enumerate(notifications, 1):
                title, message, notif_type, created_at = notification
                print(f"🔔 Notification {i}:")
                print(f"   Title: {title}")
                print(f"   Type: {notif_type}")
                print(f"   Created: {created_at}")
                print(f"   Message: {message}")
                
                # Check if manager name "Ganesh Raut" appears in message
                if "Ganesh Raut" in message:
                    print(f"   ✅ Manager name 'Ganesh Raut' found in message")
                else:
                    print(f"   ❌ Manager name 'Ganesh Raut' NOT found in message")
                print()
            
            # Also check manager's notifications
            print("👨‍💼 Manager (Ganesh Raut) notifications:")
            manager_result = await session.execute(
                text("""
                    SELECT 
                        n.title,
                        n.message,
                        n.notification_type,
                        n.created_at
                    FROM notifications n
                    JOIN employees e ON n.recipient_id = e.id
                    WHERE e.employee_id = 'IEIPL2573'
                    ORDER BY n.created_at DESC
                    LIMIT 3
                """)
            )
            manager_notifications = manager_result.fetchall()
            
            for i, notification in enumerate(manager_notifications, 1):
                title, message, notif_type, created_at = notification
                print(f"🔔 Manager Notification {i}:")
                print(f"   Title: {title}")
                print(f"   Type: {notif_type}")
                print(f"   Message: {message}")
                print()
                        
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_simple_notification())