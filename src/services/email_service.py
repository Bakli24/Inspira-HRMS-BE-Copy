"""Email service for sending notifications via SMTP"""

import smtplib
import logging
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart  
from email.mime.base import MIMEBase
from email import encoders
from typing import List, Optional, Dict, Any
from pathlib import Path

from src.core.config import get_settings
from src.models.employee import Employee


logger = logging.getLogger(__name__)


class EmailService:
    """Service for sending emails via SMTP"""
    
    def __init__(self):
        self.settings = get_settings()
        
    async def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None,
        cc_emails: Optional[List[str]] = None,
        bcc_emails: Optional[List[str]] = None,
        attachments: Optional[List[str]] = None,
        from_email: Optional[str] = None,
        from_name: Optional[str] = None
    ) -> bool:
        """
        Send an email via SMTP
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            html_content: HTML content of the email
            text_content: Plain text content (optional)
            cc_emails: List of CC email addresses
            bcc_emails: List of BCC email addresses
            attachments: List of file paths to attach
            from_email: Sender email (uses config default if not provided)
            from_name: Sender name (uses config default if not provided)
            
        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            # Use configured email settings
            smtp_host = self.settings.smtp_host
            smtp_port = self.settings.smtp_port
            smtp_user = self.settings.smtp_user
            smtp_password = self.settings.smtp_password
            
            if not smtp_user or not smtp_password:
                logger.error("SMTP credentials not configured")
                return False
            
            # Set defaults
            if not from_email:
                from_email = self.settings.emails_from_email or smtp_user
            if not from_name:
                from_name = self.settings.emails_from_name
                
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = f"{from_name} <{from_email}>" if from_name else from_email
            msg['To'] = to_email
            msg['Subject'] = subject
            
            if cc_emails:
                msg['Cc'] = ', '.join(cc_emails)
            if bcc_emails:
                msg['Bcc'] = ', '.join(bcc_emails)
            
            # Add text and HTML parts
            if text_content:
                text_part = MIMEText(text_content, 'plain', 'utf-8')
                msg.attach(text_part)
                
            html_part = MIMEText(html_content, 'html', 'utf-8')
            msg.attach(html_part)
            
            # Add attachments if any
            if attachments:
                for attachment_path in attachments:
                    if Path(attachment_path).exists():
                        with open(attachment_path, "rb") as attachment:
                            part = MIMEBase('application', 'octet-stream')
                            part.set_payload(attachment.read())
                            encoders.encode_base64(part)
                            part.add_header(
                                'Content-Disposition',
                                f'attachment; filename= {Path(attachment_path).name}'
                            )
                            msg.attach(part)
            
            # Prepare recipient list
            recipients = [to_email]
            if cc_emails:
                recipients.extend(cc_emails)
            if bcc_emails:
                recipients.extend(bcc_emails)
            
            # Send email with enhanced debugging
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                # Enable debug output for troubleshooting
                server.set_debuglevel(1) if logger.level <= logging.DEBUG else None
                
                # Enable STARTTLS encryption (required for Outlook)
                server.starttls()
                
                # Verify TLS connection
                logger.info(f"TLS connection established with {smtp_host}")
                
                # Login with credentials
                logger.info(f"Attempting login for user: {smtp_user}")
                server.login(smtp_user, smtp_password)
                logger.info("SMTP authentication successful")
                
                # Send the email
                server.sendmail(from_email, recipients, msg.as_string())
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False
    
    async def send_workflow_email(
        self,
        template_name: str,
        to_employee: Employee,
        template_data: Dict[str, Any],
        cc_employees: Optional[List[Employee]] = None,
        manager: Optional[Employee] = None
    ) -> bool:
        """
        Send workflow-related email using templates
        
        Args:
            template_name: Name of the email template
            to_employee: Recipient employee
            template_data: Data to populate the template
            cc_employees: List of employees to CC
            manager: Manager employee (for manager-specific templates)
            
        Returns:
            bool: True if email sent successfully
        """
        try:
            # Get template
            template = EmailTemplateService.get_template(template_name)
            if not template:
                logger.error(f"Email template '{template_name}' not found")
                return False
            
            # Prepare template data
            template_context = {
                'employee_name': f"{to_employee.first_name} {to_employee.last_name}".strip(),
                'employee_first_name': to_employee.first_name,
                'employee_email': to_employee.email,
                'current_date': datetime.now().strftime('%B %d, %Y'),
                'current_time': datetime.now().strftime('%I:%M %p'),
                **template_data
            }
            
            # Add manager data if provided
            if manager:
                template_context.update({
                    'manager_name': f"{manager.first_name} {manager.last_name}".strip(),
                    'manager_first_name': manager.first_name,
                    'manager_email': manager.email
                })
            
            # Render template
            subject = template['subject'].format(**template_context)
            html_content = template['html_body'].format(**template_context)
            text_content = template.get('text_body', '').format(**template_context) if template.get('text_body') else None
            
            # Prepare CC list
            cc_emails = []
            if cc_employees:
                cc_emails = [emp.email for emp in cc_employees if emp.email]
            
            # Send email
            return await self.send_email(
                to_email=to_employee.email,
                subject=subject,
                html_content=html_content,
                text_content=text_content,
                cc_emails=cc_emails if cc_emails else None
            )
            
        except Exception as e:
            logger.error(f"Failed to send workflow email '{template_name}' to {to_employee.email}: {str(e)}")
            return False


class EmailTemplateService:
    """Service for managing email templates"""
    
    # Email templates storage
    TEMPLATES = {}
    
    @classmethod
    def register_template(cls, name: str, template: Dict[str, str]):
        """Register an email template"""
        cls.TEMPLATES[name] = template
    
    @classmethod
    def get_template(cls, name: str) -> Optional[Dict[str, str]]:
        """Get an email template by name"""
        return cls.TEMPLATES.get(name)
    
    @classmethod
    def list_templates(cls) -> List[str]:
        """List all available template names"""
        return list(cls.TEMPLATES.keys())


# Register workflow email templates
def register_workflow_templates():
    """Register all workflow email templates"""
    
    # 1. Regularization Request Submitted (To Manager for approval)
    EmailTemplateService.register_template('regularization_request_submitted', {
        'subject': 'Action Required: Attendance Regularization Request from {employee_name}',
        'html_body': '''
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c5aa0;">Attendance Regularization Request</h2>
                
                <p>Hi <strong>{manager_name}</strong>,</p>
                
                <p><strong>{employee_name}</strong> has submitted a regularization request for the date <strong>{date}</strong>.</p>
                
                <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #2c5aa0; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #2c5aa0;">Request Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Date:</strong> {date}</li>
                        <li><strong>Reason:</strong> {reason}</li>
                        <li><strong>Location:</strong> {location}</li>
                        <li><strong>Submitted On:</strong> {submission_date}</li>
                    </ul>
                </div>
                
                <p>Please review and take necessary action within <strong>7 days</strong>. Inaction will result in auto-approval as per policy.</p>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{approval_link}" style="background-color: #28a745; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block;">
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
        ''',
        'text_body': '''
        Hi {manager_name},

        {employee_name} has submitted a regularization request for the date {date}.

        Details:
        - Date: {date}
        - Reason: {reason}  
        - Location: {location}
        - Submitted On: {submission_date}

        Please review and take necessary action within 7 days. Inaction will result in auto-approval as per policy.

        Approve/Reject here: {approval_link}

        Thanks & Regards,
        HRMS System
        '''
    })
    
    # 2. Comp-Off Request Submitted (To Manager for approval)
    EmailTemplateService.register_template('compoff_request_submitted', {
        'subject': 'Approval Required: Comp-Off Request from {employee_name}',
        'html_body': '''
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c5aa0;">Compensatory Off Request</h2>
                
                <p>Hi <strong>{manager_name}</strong>,</p>
                
                <p><strong>{employee_name}</strong> has requested a compensatory off for the date <strong>{work_date}</strong>, worked during <strong>{work_context}</strong>.</p>
                
                <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #2c5aa0; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #2c5aa0;">Request Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Work Date:</strong> {work_date}</li>
                        <li><strong>Work Context:</strong> {work_context}</li>
                        <li><strong>Comp-off to be availed on:</strong> {requested_date}</li>
                        <li><strong>Reason/Remarks:</strong> {employee_remarks}</li>
                        <li><strong>Credits Requested:</strong> {credits_requested}</li>
                    </ul>
                </div>
                
                <p>Please approve or reject the request within <strong>7 days</strong>. Requests not acted upon by the 21st of the month will be auto-approved.</p>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{portal_link}" style="background-color: #28a745; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block;">
                        Access Request
                    </a>
                </div>
                
                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">
                
                <p style="color: #666; font-size: 14px;">
                    Regards,<br>
                    <strong>HR Portal</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        ''',
        'text_body': '''
        Hi {manager_name},

        {employee_name} has requested a compensatory off for the date {work_date}, worked during {work_context}.

        Details:
        - Work Date: {work_date}
        - Work Context: {work_context}  
        - Reason/Remarks: {employee_remarks}
        - Comp-off to be availed on: {requested_date}
        - Credits Requested: {credits_requested}

        Please approve or reject the request within 7 days. Requests not acted upon by the 21st of the month will be auto-approved.

        Access request here: {portal_link}

        Regards,
        HR Portal
        '''
    })
    
    # 3. Comp-Off Approved Notification (To Employee)
    EmailTemplateService.register_template('compoff_approved', {
        'subject': 'Comp-Off Request Approved – {work_date}',
        'html_body': '''
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745;">✅ Comp-Off Request Approved</h2>
                
                <p>Hi <strong>{employee_name}</strong>,</p>
                
                <p>Your Comp-Off request for <strong>{work_date}</strong> has been approved by your manager.</p>
                
                <div style="background-color: #d4edda; padding: 15px; border-left: 4px solid #28a745; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #155724;">Approved Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Work Date:</strong> {work_date}</li>
                        <li><strong>Approved Comp-Off Date:</strong> {requested_date}</li>
                        <li><strong>Credits Approved:</strong> {credits_approved}</li>
                        <li><strong>Approved By:</strong> {manager_name}</li>
                        <li><strong>Approved On:</strong> {approval_date}</li>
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
        ''',
        'text_body': '''
        Hi {employee_name},

        Your Comp-Off request for {work_date} has been approved by your manager.

        Approved Details:
        - Work Date: {work_date}
        - Approved Comp-Off Date: {requested_date}
        - Credits Approved: {credits_approved}
        - Approved By: {manager_name}
        - Approved On: {approval_date}

        Please ensure to utilize the comp-off within 90 days as per policy.

        Thanks,
        HRMS System
        '''
    })
    
    # 4. Comp-Off Rejected Notification (To Employee)  
    EmailTemplateService.register_template('compoff_rejected', {
        'subject': 'Comp-Off Request Rejected – {work_date}',
        'html_body': '''
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545;">❌ Comp-Off Request Rejected</h2>
                
                <p>Hi <strong>{employee_name}</strong>,</p>
                
                <p>Your Comp-Off request for <strong>{work_date}</strong> has been rejected by your manager.</p>
                
                <div style="background-color: #f8d7da; padding: 15px; border-left: 4px solid #dc3545; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #721c24;">Rejection Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Work Date:</strong> {work_date}</li>
                        <li><strong>Requested Date:</strong> {requested_date}</li>
                        <li><strong>Rejected By:</strong> {manager_name}</li>
                        <li><strong>Rejected On:</strong> {rejection_date}</li>
                        <li><strong>Remarks:</strong> {rejection_comments}</li>
                    </ul>
                </div>
                
                <p>If you believe this rejection is incorrect or need clarification, please contact your manager or HR department.</p>
                
                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">
                
                <p style="color: #666; font-size: 14px;">
                    Thanks,<br>
                    <strong>HRMS System</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        ''',
        'text_body': '''
        Hi {employee_name},

        Your Comp-Off request for {work_date} has been rejected by your manager.

        Rejection Details:
        - Work Date: {work_date}
        - Requested Date: {requested_date}
        - Rejected By: {manager_name}
        - Rejected On: {rejection_date}
        - Remarks: {rejection_comments}

        If you believe this rejection is incorrect or need clarification, please contact your manager or HR department.

        Thanks,
        HRMS System
        '''
    })


# Initialize templates on module load
register_workflow_templates()