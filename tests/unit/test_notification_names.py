#!/usr/bin/env python3
"""
Test script to verify notifications show manager names correctly
"""

import asyncio
from datetime import date, datetime

from sqlalchemy import desc, select, text

from src.db.database import AsyncSessionLocal
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.employee import Employee
from src.services.compoff_service import auto_generate_compoff, handle_approval_status_change


async def test_notification_names():
    """Test that notifications show manager names correctly"""

    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing Notification Manager Names")
            print("=" * 50)

            # Get employee and manager details
            employee_result = await session.execute(
                select(Employee).where(Employee.employee_id == "IEIPL2708")
            )
            employee = employee_result.scalar_one_or_none()

            if not employee:
                print("❌ Employee IEIPL2708 not found")
                return

            # Load manager relationship
            await session.refresh(employee, ["manager_l1"])

            print(
                f"👤 Employee: {employee.first_name} {employee.last_name} ({employee.employee_id})"
            )

            if employee.manager_l1:
                print(
                    f"👨‍💼 Manager: {employee.manager_l1.first_name} {employee.manager_l1.last_name} ({employee.manager_l1.employee_id})"
                )
            else:
                print("⚠️  No manager found")
                return

            # Clear existing notifications for clean test
            await session.execute(
                text("DELETE FROM notifications WHERE recipient_id = :employee_id"),
                {"employee_id": employee.id},
            )
            await session.commit()

            # Test 1: Create comp-off request and check submission notification
            print(f"\n🎯 Test 1: Creating comp-off request...")

            punch_in = datetime(2025, 8, 9, 9, 0)  # Tomorrow 9 AM
            punch_out = datetime(2025, 8, 9, 18, 0)  # Tomorrow 6 PM (9 hours on Saturday)

            result = await auto_generate_compoff(
                session=session, person_id=employee.id, punch_in=punch_in, punch_out=punch_out
            )

            if result:
                print("✅ Comp-off request created")

                # Check submission notification
                notification_result = await session.execute(
                    text(
                        """
                        SELECT title, message FROM notifications
                        WHERE recipient_id = :employee_id
                        AND title = 'Comp-Off Credit Request Submitted'
                        ORDER BY created_at DESC LIMIT 1
                    """
                    ),
                    {"employee_id": employee.id},
                )
                submission_notification = notification_result.fetchone()

                if submission_notification:
                    print(f"📧 Submission Notification:")
                    print(f"   Title: {submission_notification[0]}")
                    print(f"   Message: {submission_notification[1]}")

                    # Check if manager name is in the message
                    manager_full_name = (
                        f"{employee.manager_l1.first_name} {employee.manager_l1.last_name}"
                    )
                    if manager_full_name in submission_notification[1]:
                        print(
                            f"   ✅ Manager name '{manager_full_name}' found in submission notification"
                        )
                    else:
                        print(
                            f"   ❌ Manager name '{manager_full_name}' NOT found in submission notification"
                        )

            # Test 2: Approve the request and check approval notification
            print(f"\n🎯 Test 2: Approving request by manager...")

            # Get the approval request
            approval_result = await session.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.requester_id == employee.id,
                    ApprovalRequest.status == ApprovalStatus.PENDING,
                )
                .order_by(desc(ApprovalRequest.created_at))
                .limit(1)
            )
            approval_request = approval_result.scalar_one_or_none()

            if approval_request:
                # Approve it with manager ID
                await handle_approval_status_change(
                    session=session,
                    approval_request_id=approval_request.id,
                    new_status=ApprovalStatus.APPROVED,
                    approver_id=employee.manager_l1_id,
                )

                print("✅ Approval processed")

                # Check approval notification
                approval_notification_result = await session.execute(
                    text(
                        """
                        SELECT title, message FROM notifications
                        WHERE recipient_id = :employee_id
                        AND title = 'Comp-Off Credit Approved'
                        ORDER BY created_at DESC LIMIT 1
                    """
                    ),
                    {"employee_id": employee.id},
                )
                approval_notification = approval_notification_result.fetchone()

                if approval_notification:
                    print(f"📧 Approval Notification:")
                    print(f"   Title: {approval_notification[0]}")
                    print(f"   Message: {approval_notification[1]}")

                    # Check if manager name is in the message
                    manager_full_name = (
                        f"{employee.manager_l1.first_name} {employee.manager_l1.last_name}"
                    )
                    if manager_full_name in approval_notification[1]:
                        print(
                            f"   ✅ Manager name '{manager_full_name}' found in approval notification"
                        )
                    else:
                        print(
                            f"   ❌ Manager name '{manager_full_name}' NOT found in approval notification"
                        )

            print(f"\n🎉 Notification name test completed!")

        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback

            traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_notification_names())
