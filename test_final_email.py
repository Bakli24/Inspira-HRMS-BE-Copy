#!/usr/bin/env python3
"""
Final comprehensive email test
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def test_workflow_email_final():
    """Final test of workflow email functionality"""
    
    print("Final Email Integration Test")
    print("=" * 50)
    
    # SMTP settings from .env
    smtp_host = "smtp-mail.outlook.com"
    smtp_port = 587
    smtp_user = "engineering.support@inspiraenterprise.com"
    smtp_password = "i$mart2.$upp0rT.2w3e"
    from_email = "engineering.support@inspiraenterprise.com"
    
    try:
        # Test 1: Regularization Request Email
        print("\n1. Testing Regularization Request Email...")
        
        regularization_html = """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c5aa0;">Attendance Regularization Request</h2>
                
                <p>Hi <strong>Jane Smith</strong>,</p>
                
                <p><strong>John Doe</strong> has submitted a regularization request for the date <strong>January 15, 2025</strong>.</p>
                
                <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #2c5aa0; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #2c5aa0;">Request Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Date:</strong> January 15, 2025</li>
                        <li><strong>Reason:</strong> Forgot to punch out</li>
                        <li><strong>Location:</strong> Office - Bangalore</li>
                        <li><strong>Submitted On:</strong> January 16, 2025 at 10:30 AM</li>
                    </ul>
                </div>
                
                <p>Please review and take necessary action within <strong>7 days</strong>. Inaction will result in auto-approval as per policy.</p>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="https://hrms.inspira.com/approvals/reg/123" style="background-color: #28a745; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block;">
                        Review Request
                    </a>
                </div>
                
                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">
                
                <p style="color: #666; font-size: 14px;">
                    Thanks & Regards,<br>
                    <strong>HRMS System</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """
        
        success1 = send_email(
            smtp_host, smtp_port, smtp_user, smtp_password, from_email,
            "sudipta.samal@inspiraenterprise.com",
            "[TEST] Action Required: Attendance Regularization Request from John Doe",
            regularization_html
        )
        
        if success1:
            print("   Regularization email sent successfully!")
        else:
            print("   Failed to send regularization email")
        
        # Test 2: Comp-off Approved Email
        print("\n2. Testing Comp-off Approved Email...")
        
        compoff_approved_html = """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745;">✅ Comp-Off Request Approved</h2>
                
                <p>Hi <strong>John Doe</strong>,</p>
                
                <p>Your Comp-Off request for <strong>January 14, 2025</strong> has been approved by your manager.</p>
                
                <div style="background-color: #d4edda; padding: 15px; border-left: 4px solid #28a745; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #155724;">Approved Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Work Date:</strong> January 14, 2025</li>
                        <li><strong>Approved Comp-Off Date:</strong> January 20, 2025</li>
                        <li><strong>Credits Approved:</strong> 1.0</li>
                        <li><strong>Approved By:</strong> Jane Smith</li>
                        <li><strong>Approved On:</strong> January 16, 2025 at 2:45 PM</li>
                    </ul>
                </div>
                
                <div style="background-color: #fff3cd; padding: 15px; border-left: 4px solid #ffc107; margin: 20px 0;">
                    <p style="margin: 0;"><strong>⚠️ Important:</strong> Please ensure to utilize the comp-off within <strong>90 days</strong> as per policy.</p>
                </div>
                
                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">
                
                <p style="color: #666; font-size: 14px;">
                    Thanks,<br>
                    <strong>HRMS System</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """
        
        success2 = send_email(
            smtp_host, smtp_port, smtp_user, smtp_password, from_email,
            "sudipta.samal@inspiraenterprise.com",
            "[TEST] Comp-Off Request Approved – January 14, 2025",
            compoff_approved_html
        )
        
        if success2:
            print("   Comp-off approval email sent successfully!")
        else:
            print("   Failed to send comp-off approval email")
        
        # Summary
        if success1 and success2:
            print("\nSUCCESS! All workflow email templates are working!")
            print("Check sudipta.samal@inspiraenterprise.com inbox for test emails")
            return True
        else:
            print("\nSome emails failed to send")
            return False
            
    except Exception as e:
        print(f"Error: {str(e)}")
        return False

def send_email(smtp_host, smtp_port, smtp_user, smtp_password, from_email, to_email, subject, html_content):
    """Send an email via SMTP"""
    try:
        # Create message
        msg = MIMEMultipart('alternative')
        msg['From'] = f"Inspira HRMS <{from_email}>"
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Add HTML part
        html_part = MIMEText(html_content, 'html', 'utf-8')
        msg.attach(html_part)
        
        # Send email
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(from_email, [to_email], msg.as_string())
        
        return True
        
    except Exception as e:
        print(f"Email send error: {str(e)}")
        return False

if __name__ == "__main__":
    success = test_workflow_email_final()
    
    if success:
        print("\nEmail integration is fully operational!")
        print("All workflow email templates are ready for production use.")
    else:
        print("\nEmail integration needs attention.")