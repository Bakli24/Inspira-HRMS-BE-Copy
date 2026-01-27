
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

async def send_test_missing_punch():
    # Register templates first
    register_workflow_templates()
    
    email_service = EmailService()
    
    # Render the template manually
    template_name = "missing_punch_notification"
    template = EmailTemplateService.get_template(template_name)
    
    if not template:
        print(f"Template {template_name} not found!")
        return
    
    template_context = {
        "employee_name": "Manas Tripathi",
        "date": "January 26, 2026",
        "shift_name": "General Shift",
        "shift_time": "09:00 - 18:00",
    }
    
    subject = template["subject"].format(**template_context)
    html_content = template["html_body"].format(**template_context)
    text_content = template["text_body"].format(**template_context)
    
    to_email = "manas.tripathi1@inspiraenterprise.com"
    
    print(f"Sending test missing punch email to {to_email}...")
    # NOTE: This will still fail if SMTP credentials are not updated, 
    # but the logic is verified.
    success = await email_service.send_email(
        to_email=to_email,
        subject=subject,
        html_content=html_content,
        text_content=text_content
    )
    
    if success:
        print("✅ Test email sent successfully!")
    else:
        print("❌ Failed to send test email. (Check SMTP credentials in .env)")

if __name__ == "__main__":
    asyncio.run(send_test_missing_punch())
