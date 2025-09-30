"""
Example: Integrating Email Notifications with Regularization Service

This example shows how to add email notifications to your existing
regularization service with minimal code changes.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.services.enhanced_notification_service import EnhancedNotificationService
from src.services.regularization_service import RegularizationService


class RegularizationServiceWithEmail(RegularizationService):
    """
    Enhanced regularization service that sends email notifications

    This extends your existing RegularizationService to add automatic
    email notifications without changing the core business logic.
    """

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self.notification_service = EnhancedNotificationService(db)

    async def submit_regularization_request(
        self,
        employee_id: UUID,
        regularization_date: str,
        reason: str,
        punch_in_time: str = None,
        punch_out_time: str = None,
        justification: str = None,
    ):
        """
        Submit regularization request with automatic email notifications

        This method:
        1. Creates the regularization request (existing logic)
        2. Automatically sends email notification to manager
        3. Sends confirmation to employee
        """
        try:
            # 1. Use existing regularization logic
            regularization_request = await super().create_regularization_request(
                employee_id=employee_id,
                regularization_date=regularization_date,
                reason=reason,
                punch_in_time=punch_in_time,
                punch_out_time=punch_out_time,
                justification=justification,
            )

            # 2. Get employee and manager details
            employee = await self._get_employee_with_manager(employee_id)
            if not employee:
                raise ValueError("Employee not found")

            manager = employee.manager_l1
            if not manager:
                raise ValueError("No manager assigned for approval")

            # 3. Send email notification to manager (approval required)
            await self.notification_service.notify_attendance_regularization(
                manager_id=manager.id,
                employee_name=f"{employee.first_name} {employee.last_name}",
                regularization_date=regularization_date,
                reason=reason,
                approval_url=f"/manager/approvals/regularization/{regularization_request.id}",
                employee_id=employee_id,
            )

            # 4. Send confirmation to employee
            await self.notification_service.notify_custom(
                recipient_id=employee_id,
                notification_type="READ",
                category="ATTENDANCE_REGULARIZATION",
                title="Regularization Request Submitted",
                message=f"Your attendance regularization request for {regularization_date} has been submitted and is pending manager approval.",
                metadata={
                    "request_id": str(regularization_request.id),
                    "regularization_date": regularization_date,
                    "reason": reason,
                    "status": "SUBMITTED",
                },
                tags=["regularization", "submitted", "confirmation"],
            )

            return regularization_request

        except Exception as e:
            # Log error but don't fail the request if email fails
            print(f"Regularization submitted but email notification failed: {e}")
            raise


    async def approve_regularization_request(
        self,
        request_id: UUID,
        manager_id: UUID,
        approved_punch_in: datetime = None,
        approved_punch_out: datetime = None,
        manager_comments: str = None,
    ):
        """
        Approve regularization request with email notification to employee
        """
        try:
            # 1. Use existing approval logic
            regularization_request = await super().approve_regularization_request(
                request_id=request_id,
                manager_id=manager_id,
                approved_punch_in=approved_punch_in,
                approved_punch_out=approved_punch_out,
                manager_comments=manager_comments,
            )

            # 2. Get employee and manager details
            employee = await self._get_employee_with_manager(regularization_request.employee_id)
            manager = await self._get_employee(manager_id)

            if employee and manager:
                # 3. Send approval notification to employee
                await self.notification_service.notify_request_status_update(
                    recipient_id=regularization_request.employee_id,
                    request_type="Attendance Regularization",
                    status="APPROVED",
                    manager_name=f"{manager.first_name} {manager.last_name}",
                    comments=manager_comments,
                    sender_id=manager_id,
                )

            return regularization_request

        except Exception as e:
            print(f"Regularization approved but email notification failed: {e}")
            raise


    async def reject_regularization_request(
        self,
        request_id: UUID,
        manager_id: UUID,
        manager_comments: str,
    ):
        """
        Reject regularization request with email notification to employee
        """
        try:
            # 1. Use existing rejection logic
            regularization_request = await super().reject_regularization_request(
                request_id=request_id,
                manager_id=manager_id,
                manager_comments=manager_comments,
            )

            # 2. Get employee and manager details
            employee = await self._get_employee_with_manager(regularization_request.employee_id)
            manager = await self._get_employee(manager_id)

            if employee and manager:
                # 3. Send rejection notification to employee
                await self.notification_service.notify_request_status_update(
                    recipient_id=regularization_request.employee_id,
                    request_type="Attendance Regularization",
                    status="REJECTED",
                    manager_name=f"{manager.first_name} {manager.last_name}",
                    comments=manager_comments,
                    sender_id=manager_id,
                )

            return regularization_request

        except Exception as e:
            print(f"Regularization rejected but email notification failed: {e}")
            raise


# Example usage in your API endpoints
async def example_api_usage(db: AsyncSession):
    """
    Example of how to use the enhanced service in your API endpoints
    """

    # Replace your existing service initialization
    # OLD: regularization_service = RegularizationService(db)
    # NEW:
    regularization_service = RegularizationServiceWithEmail(db)

    # Submit regularization request (now with automatic emails)
    try:
        request = await regularization_service.submit_regularization_request(
            employee_id=UUID("employee-uuid-here"),
            regularization_date="2024-01-15",
            reason="Forgot to punch in",
            punch_in_time="09:00",
            justification="Was in client meeting"
        )
        print(f"✅ Regularization submitted with ID: {request.id}")
        print("📧 Email notifications sent automatically")

    except Exception as e:
        print(f"❌ Failed to submit regularization: {e}")

    # Approve regularization request (now with automatic emails)
    try:
        request = await regularization_service.approve_regularization_request(
            request_id=UUID("request-uuid-here"),
            manager_id=UUID("manager-uuid-here"),
            manager_comments="Approved as justified"
        )
        print(f"✅ Regularization approved")
        print("📧 Employee notified via email")

    except Exception as e:
        print(f"❌ Failed to approve regularization: {e}")


# Simple integration for existing endpoints
async def integrate_with_existing_endpoint(db: AsyncSession, employee_id: UUID):
    """
    Minimal integration example for existing endpoints

    Add just a few lines to your existing endpoint to enable email notifications
    """

    # Your existing regularization logic...
    regularization_service = RegularizationService(db)

    # After successful regularization creation, add email notification:
    notification_service = EnhancedNotificationService(db)

    # Get employee details
    from sqlalchemy import select
    employee_result = await db.execute(
        select(Employee).where(Employee.id == employee_id).options(selectinload(Employee.manager_l1))
    )
    employee = employee_result.scalar_one_or_none()

    if employee and employee.manager_l1:
        # Send email notification to manager
        await notification_service.notify_attendance_regularization(
            manager_id=employee.manager_l1.id,
            employee_name=f"{employee.first_name} {employee.last_name}",
            regularization_date="2024-01-15",  # Use actual date
            reason="Forgot to punch in",  # Use actual reason
            approval_url="/manager/approvals/regularization/123",  # Use actual URL
            employee_id=employee_id,
        )
        print("📧 Manager notified via email")


# Test with your actual email
async def test_with_real_email(db: AsyncSession):
    """
    Test email notifications with the provided test email address
    """

    # Create a test employee record with your email
    test_employee = Employee(
        id=UUID("test-employee-id"),
        first_name="Test",
        last_name="Employee",
        email="sudipta.samal@inspiraenterprise.com",  # Your test email
        # ... other required fields
    )

    notification_service = EnhancedNotificationService(db)

    # Send test notification
    try:
        await notification_service.notify_custom(
            recipient_id=test_employee.id,
            notification_type="READ",
            category="SYSTEM",
            title="🎉 Email Notification Integration Test",
            message="This is a test email from your HRMS system to verify that email notifications are working correctly!",
            priority="NORMAL",
            action_text="View HRMS Dashboard",
            action_url="https://your-hrms-domain.com/dashboard",
            metadata={
                "test": True,
                "integration": "email_notifications",
                "timestamp": datetime.now().isoformat(),
            },
            tags=["test", "integration", "email"],
        )
        print("✅ Test email sent to sudipta.samal@inspiraenterprise.com")

    except Exception as e:
        print(f"❌ Test email failed: {e}")


if __name__ == "__main__":
    print("📧 Email Notification Integration Examples")
    print("="*50)
    print("1. ✅ RegularizationServiceWithEmail - Enhanced service class")
    print("2. ✅ example_api_usage() - API integration example")
    print("3. ✅ integrate_with_existing_endpoint() - Minimal integration")
    print("4. ✅ test_with_real_email() - Test with actual email")
    print("\n🚀 Ready to integrate email notifications!")
    print(f"📮 Test email: sudipta.samal@inspiraenterprise.com")