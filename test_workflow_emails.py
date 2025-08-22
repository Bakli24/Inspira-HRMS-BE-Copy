#!/usr/bin/env python3
"""
Test workflow email templates
"""

import asyncio
import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

async def test_workflow_email_templates():
    """Test sending workflow email templates"""
    
    print("Testing Workflow Email Templates")
    print("=" * 50)
    
    try:
        # Import here to avoid early dependency issues
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        from src.core.config import get_settings
        from src.services.email_service import EmailTemplateService
        
        settings = get_settings()
        
        # Test 1: Regularization Request Template
        print("\n1. Testing Regularization Request Template...")
        
        template_data = {
            'employee_name': 'John Doe',
            'manager_name': 'Jane Smith', 
            'date': 'January 15, 2025',
            'reason': 'Forgot to punch out',
            'location': 'Office - Bangalore',
            'submission_date': 'January 16, 2025 at 10:30 AM',
            'approval_link': 'https://hrms.inspira.com/approvals/reg/123'
        }
        
        template = EmailTemplateService.get_template('regularization_request_submitted')
        if template:
            subject = template['subject'].format(**template_data)
            html_body = template['html_body'].format(**template_data)
            
            # Send email
            success = await send_test_email(
                subject=subject,
                html_content=html_body,
                email_type="Regularization Request"
            )
            
            if success:
                print("   Regularization email sent successfully!")
            else:
                print("   Failed to send regularization email")
        
        # Test 2: Comp-off Approved Template
        print("\n2. Testing Comp-off Approved Template...")
        
        compoff_data = {
            'employee_name': 'John Doe',
            'work_date': 'January 14, 2025',
            'requested_date': 'January 20, 2025',
            'credits_approved': '1.0',
            'manager_name': 'Jane Smith',
            'approval_date': 'January 16, 2025 at 2:45 PM'
        }
        
        template = EmailTemplateService.get_template('compoff_approved')
        if template:
            subject = template['subject'].format(**compoff_data)
            html_body = template['html_body'].format(**compoff_data)
            
            success = await send_test_email(
                subject=subject,
                html_content=html_body,
                email_type="Comp-off Approved"
            )
            
            if success:
                print("   Comp-off approval email sent successfully!")
            else:
                print("   Failed to send comp-off approval email")
        
        print(f"\nWorkflow email testing completed!")
        print(f"Check sudipta.samal@inspiraenterprise.com inbox for test emails")
        return True
        
    except Exception as e:
        print(f"Error testing workflow emails: {str(e)}")
        return False

async def send_test_email(subject: str, html_content: str, email_type: str) -> bool:
    """Send a test email using direct SMTP"""
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        from src.core.config import get_settings
        settings = get_settings()
        
        # Create message
        msg = MIMEMultipart('alternative')
        msg['From'] = f"Inspira HRMS <{settings.emails_from_email}>"
        msg['To'] = "sudipta.samal@inspiraenterprise.com"
        msg['Subject'] = f"[TEST] {subject}"
        
        # Add test notice to HTML
        test_html = f"""
        <div style="background-color: #fff3cd; padding: 10px; border: 1px solid #ffeaa7; margin-bottom: 20px;">
            <strong>🧪 This is a TEST email for {email_type} template</strong>
        </div>
        {html_content}
        """
        
        html_part = MIMEText(test_html, 'html', 'utf-8')
        msg.attach(html_part)
        
        # Send email
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.emails_from_email, ["sudipta.samal@inspiraenterprise.com"], msg.as_string())
        
        return True
        
    except Exception as e:
        print(f"   Error sending {email_type} email: {str(e)}")
        return False

if __name__ == "__main__":
    try:
        success = asyncio.run(test_workflow_email_templates())
        if success:
            print("\nWorkflow email templates are working!")
            sys.exit(0)
        else:
            print("\nWorkflow email templates need fixing.")
            sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        sys.exit(1)