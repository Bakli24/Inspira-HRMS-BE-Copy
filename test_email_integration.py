#!/usr/bin/env python3
"""
Test script for email integration with workflow templates.
"""

import asyncio
import sys
from datetime import datetime, date
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from src.services.email_service import EmailService, EmailTemplateService
from src.core.config import get_settings


async def test_email_templates():
    """Test email templates with sample data"""
    print("🧪 Testing Email Templates")
    print("=" * 50)
    
    # Initialize email service
    email_service = EmailService()
    settings = get_settings()
    
    # Check if email is configured
    if not settings.smtp_user or not settings.smtp_password:
        print("❌ Email not configured. Please set SMTP_USER and SMTP_PASSWORD in .env")
        return False
    
    print(f"📧 Email Configuration:")
    print(f"   SMTP Host: {settings.smtp_host}")
    print(f"   SMTP Port: {settings.smtp_port}")
    print(f"   SMTP User: {settings.smtp_user}")
    print(f"   From Email: {settings.emails_from_email}")
    print(f"   From Name: {settings.emails_from_name}")
    print()
    
    # List available templates
    templates = EmailTemplateService.list_templates()
    print(f"📋 Available Templates:")
    for i, template in enumerate(templates, 1):
        print(f"   {i}. {template}")
    print()
    
    # Test regularization request template
    print("🔧 Testing Regularization Request Template...")
    
    template_data = {
        'employee_name': 'John Doe',
        'manager_name': 'Jane Smith',
        'date': 'December 15, 2024',
        'reason': 'Forgot to punch out',
        'location': 'Office - Bangalore',
        'submission_date': 'December 16, 2024 at 10:30 AM',
        'approval_link': 'https://hrms.inspira.com/approvals/reg/123'
    }
    
    # Get template and render
    template = EmailTemplateService.get_template('regularization_request_submitted')
    if template:
        subject = template['subject'].format(**template_data)
        html_body = template['html_body'].format(**template_data)
        
        print(f"📧 Subject: {subject}")
        print(f"📝 HTML Body Preview (first 200 chars):")
        print(f"   {html_body[:200]}...")
        
        # Send test email to sudipta.samal@inspiraenterprise.com
        test_email = "sudipta.samal@inspiraenterprise.com"
        if test_email:
            print(f"📤 Sending test email to {test_email}...")
            
            success = await email_service.send_email(
                to_email=test_email,
                subject=subject,
                html_content=html_body,
                text_content=template.get('text_body', '').format(**template_data)
            )
            
            if success:
                print("✅ Test email sent successfully!")
            else:
                print("❌ Failed to send test email")
        else:
            print("⏭️  Skipping email send test")
    
    print()
    
    # Test comp-off approved template
    print("🔧 Testing Comp-Off Approved Template...")
    
    compoff_data = {
        'employee_name': 'John Doe',
        'work_date': 'December 14, 2024',
        'requested_date': 'December 20, 2024',
        'credits_approved': '1.0',
        'manager_name': 'Jane Smith',
        'approval_date': 'December 16, 2024 at 2:45 PM'
    }
    
    template = EmailTemplateService.get_template('compoff_approved')
    if template:
        subject = template['subject'].format(**compoff_data)
        print(f"📧 Subject: {subject}")
        print("✅ Comp-off template rendered successfully")
    
    print()
    print("🎉 Email template testing completed!")
    return True


async def test_smtp_connection():
    """Test SMTP connection"""
    print("🔌 Testing SMTP Connection")
    print("=" * 50)
    
    settings = get_settings()
    
    if not settings.smtp_user or not settings.smtp_password:
        print("❌ SMTP credentials not configured")
        return False
    
    try:
        import smtplib
        
        # Test connection
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            print("✅ SMTP connection successful!")
            return True
            
    except Exception as e:
        print(f"❌ SMTP connection failed: {str(e)}")
        return False


async def main():
    """Main test function"""
    print("🚀 Email Integration Testing")
    print("=" * 60)
    
    # Test SMTP connection first
    smtp_ok = await test_smtp_connection()
    print()
    
    if smtp_ok:
        # Test email templates
        templates_ok = await test_email_templates()
        
        if templates_ok:
            print("🎯 All tests passed!")
            return True
    
    print("⚠️  Some tests failed. Please check configuration.")
    return False


if __name__ == "__main__":
    success = asyncio.run(main())
    
    if success:
        print("\n✨ Email integration is ready!")
        sys.exit(0)
    else:
        print("\n❌ Email integration needs configuration.")
        sys.exit(1)