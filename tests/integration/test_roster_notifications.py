#!/usr/bin/env python3
"""
Test script for roster notifications functionality
Verifies that employees receive notifications when rosters are submitted or overridden
"""

import asyncio
import os
import sys
from datetime import date, datetime, timedelta
from uuid import UUID

# Add src to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.models.employee import Employee
from src.models.notification import Notification, NotificationCategory, NotificationType
from src.models.roster import RosterSubmission, RosterEntry
from src.services.roster_notification_service import RosterNotificationService

settings = get_settings()


class RosterNotificationTester:
    """Test class for roster notification functionality"""
    
    def __init__(self):
        self.engine = None
        self.session = None
        
    async def setup(self):
        """Setup database connection"""
        # Use the regular database URL for testing
        database_url = settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")
        self.engine = create_async_engine(database_url, echo=False)
        AsyncSessionLocal = sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
        self.session = AsyncSessionLocal()
        
    async def cleanup(self):
        """Cleanup database connection"""
        if self.session:
            await self.session.close()
        if self.engine:
            await self.engine.dispose()
            
    async def get_test_employee(self) -> Employee:
        """Get a test employee from database"""
        result = await self.session.execute(
            select(Employee).where(Employee.employee_id == "EMPID4563")
        )
        employee = result.scalar_one_or_none()
        
        if not employee:
            print("❌ Test employee EMPID4563 (Aarav) not found!")
            print("Please ensure test data exists in the database")
            return None
            
        return employee
        
    async def create_test_roster_submission(self, employee: Employee) -> RosterSubmission:
        """Create a test roster submission"""
        from src.models.roster import RosterStatus
        
        submission = RosterSubmission(
            title="Test Roster - Notification Check",
            description="Testing roster notification functionality",
            roster_start_date=date.today() + timedelta(days=1),
            roster_end_date=date.today() + timedelta(days=7),
            total_employees=1,
            total_rows=7,
            submitted_by_id=employee.id,
            status=RosterStatus.COMPLETED,
            successful_entries=7,
            failed_entries=0,
            processed_at=datetime.now(),
            processed_by_id=employee.id
        )
        
        self.session.add(submission)
        await self.session.commit()
        await self.session.refresh(submission)
        
        return submission
        
    async def create_test_roster_entries(self, submission: RosterSubmission, employee: Employee):
        """Create test roster entries for the submission"""
        from src.models.shift import Shift
        
        # Get a test shift
        shift_result = await self.session.execute(
            select(Shift).where(Shift.shift_code == "M")
        )
        shift = shift_result.scalar_one_or_none()
        
        if not shift:
            print("❌ Test shift 'M' (Morning) not found!")
            return
            
        # Create roster entries for 7 days
        for i in range(7):
            roster_date = submission.roster_start_date + timedelta(days=i)
            
            entry = RosterEntry(
                submission_id=submission.id,
                employee_id=employee.id,
                roster_date=roster_date,
                shift_id=shift.id,
                location_id=employee.location_id
            )
            
            self.session.add(entry)
            
        await self.session.commit()
        
    async def test_roster_submission_notifications(self):
        """Test notifications for regular roster submissions"""
        print("\n🧪 Testing Roster Submission Notifications")
        print("=" * 50)
        
        # Get test employee
        employee = await self.get_test_employee()
        if not employee:
            return False
            
        print(f"✅ Found test employee: {employee.first_name} {employee.last_name} ({employee.employee_id})")
        
        # Create test roster submission
        submission = await self.create_test_roster_submission(employee)
        print(f"✅ Created test roster submission: {submission.title}")
        
        # Create roster entries
        await self.create_test_roster_entries(submission, employee)
        print(f"✅ Created roster entries for 7 days")
        
        # Test notification service
        notification_service = RosterNotificationService(self.session)
        submitter_name = f"{employee.first_name} {employee.last_name}"
        
        print(f"\n📤 Sending roster submission notifications...")
        notification_ids = await notification_service.send_roster_submission_notifications(
            submission=submission,
            submitted_by_name=submitter_name
        )
        
        print(f"✅ Sent {len(notification_ids)} notifications")
        
        # Verify notifications were created
        if notification_ids:
            result = await self.session.execute(
                select(Notification).where(Notification.id.in_([UUID(nid) for nid in notification_ids]))
            )
            notifications = result.scalars().all()
            
            for notification in notifications:
                print(f"📬 Notification created:")
                print(f"   Title: {notification.title}")
                print(f"   Message: {notification.message[:100]}...")
                print(f"   Category: {notification.category}")
                print(f"   Type: {notification.notification_type}")
                print(f"   Priority: {notification.priority}")
                
        return len(notification_ids) > 0
        
    async def test_roster_override_notifications(self):
        """Test notifications for roster overrides"""
        print("\n🧪 Testing Roster Override Notifications")
        print("=" * 50)
        
        # Get test employee
        employee = await self.get_test_employee()
        if not employee:
            return False
            
        print(f"✅ Found test employee: {employee.first_name} {employee.last_name} ({employee.employee_id})")
        
        # Create test roster submission for override
        submission = await self.create_test_roster_submission(employee)
        submission.title = "Test Roster Override - Notification Check"
        submission.description = "Testing roster override notification functionality"
        await self.session.commit()
        print(f"✅ Created test roster override submission: {submission.title}")
        
        # Create test employee changes data
        affected_employee_changes = [
            {
                "employee_id": str(employee.id),
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "roster_date": (date.today() + timedelta(days=1)).strftime("%Y-%m-%d"),
                "old_shift_code": "M",
                "new_shift_code": "A",
            },
            {
                "employee_id": str(employee.id),
                "employee_name": f"{employee.first_name} {employee.last_name}",
                "roster_date": (date.today() + timedelta(days=2)).strftime("%Y-%m-%d"),
                "old_shift_code": "A",
                "new_shift_code": "WO",
            }
        ]
        
        # Test notification service
        notification_service = RosterNotificationService(self.session)
        submitter_name = f"{employee.first_name} {employee.last_name}"
        override_reason = "Testing override notifications - schedule change required"
        
        print(f"\n📤 Sending roster override notifications...")
        notification_ids = await notification_service.send_roster_override_notifications(
            submission=submission,
            submitted_by_name=submitter_name,
            override_reason=override_reason,
            affected_employee_changes=affected_employee_changes
        )
        
        print(f"✅ Sent {len(notification_ids)} notifications")
        
        # Verify notifications were created
        if notification_ids:
            result = await self.session.execute(
                select(Notification).where(Notification.id.in_([UUID(nid) for nid in notification_ids]))
            )
            notifications = result.scalars().all()
            
            for notification in notifications:
                print(f"📬 Override Notification created:")
                print(f"   Title: {notification.title}")
                print(f"   Message: {notification.message[:150]}...")
                print(f"   Category: {notification.category}")
                print(f"   Type: {notification.notification_type}")
                print(f"   Priority: {notification.priority}")
                print(f"   Override Reason in Metadata: {notification.notification_metadata.get('override_reason', 'N/A')}")
                
        return len(notification_ids) > 0
        
    async def cleanup_test_data(self):
        """Clean up test data created during testing"""
        print("\n🧹 Cleaning up test data...")
        
        # Delete test notifications
        await self.session.execute(
            text("DELETE FROM notifications WHERE title LIKE '%Test Roster%'")
        )
        
        # Delete test roster entries
        await self.session.execute(
            text("DELETE FROM roster_entries WHERE submission_id IN (SELECT id FROM roster_submissions WHERE title LIKE '%Test Roster%')")
        )
        
        # Delete test roster submissions
        await self.session.execute(
            text("DELETE FROM roster_submissions WHERE title LIKE '%Test Roster%'")
        )
        
        await self.session.commit()
        print("✅ Test data cleaned up")
        
    async def run_all_tests(self):
        """Run all roster notification tests"""
        print("🚀 Starting Roster Notification Tests")
        print("=" * 60)
        
        await self.setup()
        
        try:
            # Test regular roster submissions
            submission_test_passed = await self.test_roster_submission_notifications()
            
            # Test roster overrides
            override_test_passed = await self.test_roster_override_notifications()
            
            # Clean up test data
            await self.cleanup_test_data()
            
            # Summary
            print("\n📊 Test Summary")
            print("=" * 30)
            print(f"Roster Submission Notifications: {'✅ PASSED' if submission_test_passed else '❌ FAILED'}")
            print(f"Roster Override Notifications: {'✅ PASSED' if override_test_passed else '❌ FAILED'}")
            
            if submission_test_passed and override_test_passed:
                print("\n🎉 All tests passed! Roster notifications are working correctly.")
                return True
            else:
                print("\n❌ Some tests failed. Please check the implementation.")
                return False
                
        except Exception as e:
            print(f"\n❌ Test execution failed: {str(e)}")
            import traceback
            traceback.print_exc()
            return False
            
        finally:
            await self.cleanup()


async def main():
    """Main test execution"""
    tester = RosterNotificationTester()
    success = await tester.run_all_tests()
    
    if success:
        print("\n✅ Roster notification functionality is ready for production!")
    else:
        print("\n❌ Please fix the issues and run tests again.")
        
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)