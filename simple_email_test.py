#!/usr/bin/env python3
"""
Simple email test script
"""

import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

async def test_smtp_connection():
    """Test SMTP connection"""
    print("Testing SMTP Connection")
    print("=" * 50)
    
    try:
        # Import here to avoid dependency issues
        from src.core.config import get_settings
        settings = get_settings()
        
        print(f"SMTP Host: {settings.smtp_host}")
        print(f"SMTP Port: {settings.smtp_port}")
        print(f"SMTP User: {settings.smtp_user}")
        print(f"From Email: {settings.emails_from_email}")
        
        if not settings.smtp_user or not settings.smtp_password:
            print("X SMTP credentials not configured")
            return False
        
        import smtplib
        
        # Test connection
        print("Connecting to SMTP server...")
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            print("Starting TLS...")
            server.starttls()
            print("Logging in...")
            server.login(settings.smtp_user, settings.smtp_password)
            print("SMTP connection successful!")
            return True
            
    except Exception as e:
        print(f"X SMTP connection failed: {str(e)}")
        return False

async def test_email_send():
    """Test sending a simple email"""
    print("\nTesting Email Send")
    print("=" * 50)
    
    try:
        from src.services.email_service import EmailService
        
        email_service = EmailService()
        
        # Simple HTML email content
        html_content = """
        <html>
        <body style="font-family: Arial, sans-serif;">
            <h2 style="color: #2c5aa0;">Email Integration Test</h2>
            <p>Hello,</p>
            <p>This is a test email from the Inspira HRMS system to verify email integration is working correctly.</p>
            <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #28a745; margin: 20px 0;">
                <p><strong>Email system is operational!</strong></p>
                <p>Time: {current_time}</p>
            </div>
            <p>Best regards,<br>HRMS System</p>
        </body>
        </html>
        """.format(current_time=str(asyncio.get_event_loop().time()))
        
        text_content = """
        Email Integration Test
        
        Hello,
        
        This is a test email from the Inspira HRMS system to verify email integration is working correctly.
        
        Email system is operational!
        
        Best regards,
        HRMS System
        """
        
        success = await email_service.send_email(
            to_email="sudipta.samal@inspiraenterprise.com",
            subject="HRMS Email Integration Test",
            html_content=html_content,
            text_content=text_content
        )
        
        if success:
            print("Test email sent successfully to sudipta.samal@inspiraenterprise.com!")
        else:
            print("Failed to send test email")
        
        return success
        
    except Exception as e:
        print(f"Email send test failed: {str(e)}")
        return False

async def main():
    """Main test function"""
    print("Simple Email Integration Test")
    print("=" * 60)
    
    # Test SMTP connection first
    smtp_ok = await test_smtp_connection()
    
    if smtp_ok:
        # Test email sending
        email_ok = await test_email_send()
        
        if email_ok:
            print("\nEmail integration test passed!")
            print("Check sudipta.samal@inspiraenterprise.com inbox for test email")
            return True
    
    print("\nEmail integration test failed")
    return False

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        if success:
            print("\nEmail integration is ready!")
            sys.exit(0)
        else:
            print("\nEmail integration needs fixing.")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error: {str(e)}")
        sys.exit(1)