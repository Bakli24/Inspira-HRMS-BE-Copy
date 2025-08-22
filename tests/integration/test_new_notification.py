#!/usr/bin/env python3
"""
Test script to create a new comp-off request with updated notification messages
"""

import asyncio
from datetime import datetime, date
from sqlalchemy import select, text
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.services.compoff_service import auto_generate_compoff

async def test_new_notification():
    """Test new notification functionality with manager names"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing NEW Notification with Manager Names")
            print("=" * 50)
            
            # Get employee IEIPL2708
            employee_result = await session.execute(
                select(Employee).where(Employee.employee_id == 'IEIPL2708')
            )
            employee = employee_result.scalar_one_or_none()
            
            if not employee:
                print("❌ Employee IEIPL2708 not found")
                return
                
            print(f"👤 Employee: {employee.first_name} {employee.last_name} ({employee.employee_id})")
            
            # Create a comp-off request for tomorrow (Saturday)
            tomorrow = date(2025, 8, 10)  # Saturday
            punch_in = datetime.combine(tomorrow, datetime.min.time().replace(hour=10))
            punch_out = datetime.combine(tomorrow, datetime.min.time().replace(hour=19))
            
            print(f"📅 Creating comp-off request for: {tomorrow} (Saturday)")
            print(f"⏰ Work Hours: {punch_in.strftime('%H:%M')} - {punch_out.strftime('%H:%M')} (9 hours)")
            
            # Create the comp-off approval request
            result = await auto_generate_compoff(
                session=session,
                person_id=employee.id,
                punch_in=punch_in,
                punch_out=punch_out
            )
            
            if result:
                print("✅ Comp-off request created successfully")
                
                # Wait a moment for commit
                await asyncio.sleep(0.5)
                
                # Check the new notification message
                notification_result = await session.execute(
                    text("""
                        SELECT title, message, created_at 
                        FROM notifications 
                        WHERE recipient_id = :employee_id
                        AND title = 'Comp-Off Credit Request Submitted'
                        ORDER BY created_at DESC 
                        LIMIT 1
                    """),
                    {"employee_id": employee.id}
                )
                notification = notification_result.fetchone()
                
                if notification:
                    title, message, created_at = notification
                    print(f"\n📧 NEW Submission Notification:")
                    print(f"   Title: {title}")
                    print(f"   Created: {created_at}")
                    print(f"   Message: {message}")
                    
                    # Check if manager name is included
                    if "Ganesh Raut" in message:
                        print(f"   ✅ SUCCESS: Manager name 'Ganesh Raut' found in message!")
                    else:
                        print(f"   ❌ ISSUE: Manager name 'Ganesh Raut' still not found")
                        
                    # Check for "approval to" text
                    if "approval to" in message:
                        print(f"   ✅ SUCCESS: 'approval to' text found in message!")
                    else:
                        print(f"   ❌ ISSUE: 'approval to' text not found in message")
                
                else:
                    print("❌ No submission notification found")
                    
                # Also check manager's notification
                manager_notification_result = await session.execute(
                    text("""
                        SELECT title, message 
                        FROM notifications 
                        WHERE recipient_id = (SELECT id FROM employees WHERE employee_id = 'IEIPL2573')
                        AND title = 'Comp-Off Credit Approval Required'
                        ORDER BY created_at DESC 
                        LIMIT 1
                    """)
                )
                manager_notification = manager_notification_result.fetchone()
                
                if manager_notification:
                    title, message = manager_notification
                    print(f"\n👨‍💼 Manager's ACTION Notification:")
                    print(f"   Title: {title}")
                    print(f"   Message: {message}")
                
            else:
                print("❌ Failed to create comp-off request")
                
            print(f"\n🎉 New notification test completed!")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_new_notification())