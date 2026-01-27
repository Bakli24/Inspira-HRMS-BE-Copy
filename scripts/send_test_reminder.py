
import asyncio
import os
import sys

# Add project root to path
project_root = "/HRMS/Project/manas/Inspira-HRMS-BE"
sys.path.append(project_root)

# Load environment variables if necessary
from dotenv import load_dotenv
load_dotenv(os.path.join(project_root, ".env"))

from src.services.email_service import EmailService, EmailTemplateService, register_workflow_templates

async def send_test_email():
    # Register templates first
    register_workflow_templates()
    
    email_service = EmailService()
    
    # Render the template manually since we don't have an Employee object
    template_name = "approval_reminder"
    template = EmailTemplateService.get_template(template_name)
    
    if not template:
        print(f"Template {template_name} not found!")
        return
    
    template_context = {
        "manager_name": "Manas Tripathi",
        "pending_count": 5,
        "portal_link": "https://oneinspira.inspiraenterprise.com/approvals/inbox",
        # Default context variables usually added by EmailService
        "employee_name": "Manas Tripathi",
        "employee_first_name": "Manas",
        "current_date": "January 27, 2026",
        "current_time": "10:50 AM"
    }
    
    subject = template["subject"].format(**template_context)
    html_content = template["html_body"].format(**template_context)
    text_content = template["text_body"].format(**template_context)
    
    to_email = "manas.tripathi1@inspiraenterprise.com"
    
    print(f"Sending test email to {to_email}...")
    success = await email_service.send_email(
        to_email=to_email,
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )
    
    if success:
        print("✅ Test email sent successfully!")
    else:
        print("❌ Failed to send test email.")

if __name__ == "__main__":
    asyncio.run(send_test_email())
