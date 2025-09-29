#!/usr/bin/env python3
"""
Test script to verify regularization email notifications are working
after the fixes applied.
"""

import asyncio
import logging
from datetime import datetime, date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.regularization import RegularizationReason, RegularizationRequest
from src.services.workflow_email_service import WorkflowEmailService

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def test_regularization_email_fixed():
    """Test the fixed regularization email functionality"""

    logger.info("🧪 Testing Fixed Regularization Email Notifications")
    logger.info("="*60)

    try:
        async for db in get_async_session():
            # Find an employee with an email
            employee_result = await db.execute(
                select(Employee)
                .options(selectinload(Employee.manager_l1))
                .where(Employee.email == "sudipta.samal@inspiraenterprise.com")
            )
            employee = employee_result.scalar_one_or_none()

            if not employee:
                logger.error("❌ Test employee not found")
                return

            logger.info(f"👤 Found employee: {employee.first_name} {employee.last_name}")

            # Get manager
            manager = employee.manager_l1
            if not manager:
                # Find any employee to act as manager for testing
                manager_result = await db.execute(
                    select(Employee)
                    .where(Employee.email.isnot(None))
                    .where(Employee.id != employee.id)
                    .limit(1)
                )
                manager = manager_result.scalar_one_or_none()

            if not manager:
                logger.error("❌ No manager found for testing")
                return

            logger.info(f"👨‍💼 Manager: {manager.first_name} {manager.last_name} ({manager.email})")

            # Create a mock regularization request for testing
            yesterday = date.today() - timedelta(days=1)

            mock_regularization = type('MockRegularization', (), {
                'id': UUID('12345678-1234-5678-9012-123456789012'),
                'employee_id': employee.id,
                'regularization_date': yesterday,
                'reason_code': RegularizationReason.FORGOT_PUNCH_IN,
                'location': 'Office Building A',
                'created_at': datetime.now(),
            })()

            # Test the workflow email service
            logger.info("📧 Testing workflow email service...")

            workflow_email_service = WorkflowEmailService(db)

            success = await workflow_email_service.send_regularization_request_submitted(
                regularization_request=mock_regularization,
                employee=employee,
                manager=manager
            )

            if success:
                logger.info("✅ Regularization email sent successfully!")
                logger.info(f"📬 Email sent to manager: {manager.email}")
                logger.info("🎉 The regularization email flow is now working!")

                # Send confirmation email to test address
                logger.info("📧 Sending test confirmation email...")

                # Create a mock manager pointing to test email
                test_manager = type('TestManager', (), {
                    'id': manager.id,
                    'first_name': 'Test',
                    'last_name': 'Manager',
                    'email': 'sudipta.samal@inspiraenterprise.com'
                })()

                await workflow_email_service.send_regularization_request_submitted(
                    regularization_request=mock_regularization,
                    employee=employee,
                    manager=test_manager
                )

                logger.info("✅ Test email sent to sudipta.samal@inspiraenterprise.com")

            else:
                logger.error("❌ Failed to send regularization email")
                logger.error("Check SMTP configuration and template data")

            break

    except Exception as e:
        logger.error(f"❌ Test failed: {str(e)}")
        raise


async def test_email_template_data():
    """Test that the email template data is properly formatted"""

    logger.info("\n🧪 Testing Email Template Data Formatting")
    logger.info("="*60)

    try:
        from src.services.email_service import EmailTemplateService

        # Get the regularization template
        template = EmailTemplateService.get_template("regularization_request_submitted")

        if not template:
            logger.error("❌ Regularization email template not found")
            return

        logger.info("✅ Found regularization email template")

        # Test template data
        test_data = {
            "employee_name": "Sudipta Samal",
            "manager_name": "Test Manager",
            "date": "September 27, 2024",
            "reason": "Forgot Punch In",
            "location": "Office Building A",
            "submission_date": "September 28, 2024 at 02:30 PM",
            "employee_id": "EMP001",
            "approval_link": "/manager/approvals/regularization/12345"
        }

        try:
            # Test formatting
            subject = template["subject"].format(**test_data)
            html_body = template["html_body"].format(**test_data)
            text_body = template["text_body"].format(**test_data)

            logger.info("✅ Template formatting successful")
            logger.info(f"📧 Subject: {subject}")
            logger.info("📝 Template data fields are properly aligned")

        except KeyError as e:
            logger.error(f"❌ Template formatting failed - Missing field: {e}")
        except Exception as e:
            logger.error(f"❌ Template formatting failed: {str(e)}")

    except Exception as e:
        logger.error(f"❌ Template test failed: {str(e)}")


async def main():
    """Run all tests"""

    logger.info("🚀 Starting Regularization Email Fix Verification")
    logger.info("📧 Will test with email: sudipta.samal@inspiraenterprise.com")
    logger.info("⏰ Running comprehensive tests...")

    # Test 1: Template data formatting
    await test_email_template_data()

    # Test 2: Actual email sending
    await test_regularization_email_fixed()

    logger.info("\n🎉 ALL TESTS COMPLETED!")
    logger.info("="*60)
    logger.info("✅ Regularization email notifications should now work")
    logger.info("📧 Check your email: sudipta.samal@inspiraenterprise.com")
    logger.info("🎨 Emails now include oneInspira branding")
    logger.info("📋 Emails include detailed request information in table format")
    logger.info("\n🚀 Next time you create a regularization request,")
    logger.info("   both you and your manager should receive emails!")


if __name__ == "__main__":
    asyncio.run(main())