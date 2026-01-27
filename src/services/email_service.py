"""Email service for sending notifications via SMTP"""

import logging
import smtplib
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Dict, List, Optional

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
        from_name: Optional[str] = None,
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
        print("📬 SMTP_DEBUG: ========== SMTP EMAIL SENDING START ==========")
        print(f"📬 SMTP_DEBUG: send_email called with:")
        print(f"📬 SMTP_DEBUG:   to_email: {to_email}")
        print(f"📬 SMTP_DEBUG:   subject: {subject}")
        print(f"📬 SMTP_DEBUG:   html_content length: {len(html_content)}")
        print(f"📬 SMTP_DEBUG:   text_content: {text_content is not None}")
        print(f"📬 SMTP_DEBUG:   cc_emails: {cc_emails}")
        print(f"📬 SMTP_DEBUG:   bcc_emails: {bcc_emails}")
        print(f"📬 SMTP_DEBUG:   attachments: {attachments}")

        try:
            # Use configured email settings
            smtp_host = self.settings.smtp_host
            smtp_port = self.settings.smtp_port
            smtp_user = self.settings.smtp_user
            smtp_password = self.settings.smtp_password

            print(f"📬 SMTP_DEBUG: SMTP Configuration:")
            print(f"📬 SMTP_DEBUG:   smtp_host: {smtp_host}")
            print(f"📬 SMTP_DEBUG:   smtp_port: {smtp_port}")
            print(f"📬 SMTP_DEBUG:   smtp_user: {smtp_user}")
            print(f"📬 SMTP_DEBUG:   smtp_password: {'***' if smtp_password else 'NOT SET'}")

            if not smtp_user or not smtp_password:
                print("📬 SMTP_DEBUG: ❌ CRITICAL: SMTP credentials not configured!")
                logger.error("SMTP credentials not configured")
                return False

            print("📬 SMTP_DEBUG: ✅ SMTP credentials found")

            # Set defaults
            if not from_email:
                from_email = self.settings.emails_from_email or smtp_user
            if not from_name:
                from_name = self.settings.emails_from_name

            print(f"📬 SMTP_DEBUG: Email sender configuration:")
            print(f"📬 SMTP_DEBUG:   from_email: {from_email}")
            print(f"📬 SMTP_DEBUG:   from_name: {from_name}")

            # Create message
            print("📬 SMTP_DEBUG: Creating email message...")
            msg = MIMEMultipart("alternative")
            msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
            msg["To"] = to_email
            msg["Subject"] = subject

            if cc_emails:
                msg["Cc"] = ", ".join(cc_emails)
                print(f"📬 SMTP_DEBUG: Added CC: {cc_emails}")
            if bcc_emails:
                msg["Bcc"] = ", ".join(bcc_emails)
                print(f"📬 SMTP_DEBUG: Added BCC: {bcc_emails}")

            # Add text and HTML parts
            if text_content:
                text_part = MIMEText(text_content, "plain", "utf-8")
                msg.attach(text_part)
                print("📬 SMTP_DEBUG: ✅ Text part attached")

            html_part = MIMEText(html_content, "html", "utf-8")
            msg.attach(html_part)
            print("📬 SMTP_DEBUG: ✅ HTML part attached")

            # Add attachments if any
            if attachments:
                print(f"📬 SMTP_DEBUG: Processing {len(attachments)} attachments...")
                for attachment_path in attachments:
                    if Path(attachment_path).exists():
                        with open(attachment_path, "rb") as attachment:
                            part = MIMEBase("application", "octet-stream")
                            part.set_payload(attachment.read())
                            encoders.encode_base64(part)
                            part.add_header(
                                "Content-Disposition",
                                f"attachment; filename= {Path(attachment_path).name}",
                            )
                            msg.attach(part)
                        print(f"📬 SMTP_DEBUG: ✅ Attached: {attachment_path}")
                    else:
                        print(f"📬 SMTP_DEBUG: ⚠️ Attachment not found: {attachment_path}")

            # Prepare recipient list
            recipients = [to_email]
            if cc_emails:
                recipients.extend(cc_emails)
            if bcc_emails:
                recipients.extend(bcc_emails)

            print(f"📬 SMTP_DEBUG: Final recipient list: {recipients}")

            # Send email with enhanced debugging
            print(f"📬 SMTP_DEBUG: Connecting to SMTP server {smtp_host}:{smtp_port}...")
            with smtplib.SMTP(smtp_host, smtp_port) as server:
                print("📬 SMTP_DEBUG: ✅ SMTP connection established")

                # Enable debug output for troubleshooting
                server.set_debuglevel(1) if logger.level <= logging.DEBUG else None

                # Enable STARTTLS encryption (required for Outlook)
                print("📬 SMTP_DEBUG: Starting TLS...")
                server.starttls()
                print("📬 SMTP_DEBUG: ✅ TLS connection established")

                # Verify TLS connection
                logger.info(f"TLS connection established with {smtp_host}")

                # Login with credentials
                print(f"📬 SMTP_DEBUG: Attempting login for user: {smtp_user}")
                server.login(smtp_user, smtp_password)
                print("📬 SMTP_DEBUG: ✅ SMTP authentication successful")
                logger.info("SMTP authentication successful")

                # Send the email
                print("📬 SMTP_DEBUG: Sending email...")
                server.sendmail(from_email, recipients, msg.as_string())
                print("📬 SMTP_DEBUG: ✅ Email sent via SMTP!")

            logger.info(f"Email sent successfully to {to_email}")
            print(f"📬 SMTP_DEBUG: ✅ EMAIL SENT SUCCESSFULLY!")
            print("📬 SMTP_DEBUG: ========== SMTP EMAIL SENDING END ==========")
            return True

        except Exception as e:
            print(f"📬 SMTP_DEBUG: ❌ EXCEPTION in SMTP email sending!")
            print(f"📬 SMTP_DEBUG: Exception type: {type(e).__name__}")
            print(f"📬 SMTP_DEBUG: Exception message: {str(e)}")
            import traceback
            print(f"📬 SMTP_DEBUG: Full traceback: {traceback.format_exc()}")
            logger.error(f"Failed to send email to {to_email}: {str(e)}")
            print("📬 SMTP_DEBUG: ========== SMTP EMAIL SENDING END (ERROR) ==========")
            return False

    async def send_workflow_email(
        self,
        template_name: str,
        to_employee: Employee,
        template_data: Dict[str, Any],
        cc_employees: Optional[List[Employee]] = None,
        manager: Optional[Employee] = None,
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
        print("📧 EMAIL_SERVICE_DEBUG: ========== EMAIL SERVICE START ==========")
        print(f"📧 EMAIL_SERVICE_DEBUG: send_workflow_email called with:")
        print(f"📧 EMAIL_SERVICE_DEBUG:   template_name: {template_name}")
        print(f"📧 EMAIL_SERVICE_DEBUG:   to_employee: {to_employee.first_name} {to_employee.last_name} ({to_employee.email})")
        print(f"📧 EMAIL_SERVICE_DEBUG:   template_data keys: {list(template_data.keys())}")
        print(f"📧 EMAIL_SERVICE_DEBUG:   manager provided: {manager is not None}")
        if manager:
            print(f"📧 EMAIL_SERVICE_DEBUG:   manager: {manager.first_name} {manager.last_name} ({manager.email})")

        try:
            # Get template
            print(f"📧 EMAIL_SERVICE_DEBUG: Looking for template '{template_name}'...")
            template = EmailTemplateService.get_template(template_name)
            if not template:
                print(f"📧 EMAIL_SERVICE_DEBUG: ❌ CRITICAL: Template '{template_name}' not found!")
                print(f"📧 EMAIL_SERVICE_DEBUG: Available templates: {EmailTemplateService.list_templates()}")
                logger.error(f"Email template '{template_name}' not found")
                return False

            print(f"📧 EMAIL_SERVICE_DEBUG: ✅ Template found: {template_name}")
            print(f"📧 EMAIL_SERVICE_DEBUG: Template has keys: {list(template.keys())}")

            # Prepare template data
            print("📧 EMAIL_SERVICE_DEBUG: Preparing template context...")
            template_context = {
                "employee_name": f"{to_employee.first_name} {to_employee.last_name}".strip(),
                "employee_first_name": to_employee.first_name,
                "employee_email": to_employee.email,
                "current_date": datetime.now().strftime("%B %d, %Y"),
                "current_time": datetime.now().strftime("%I:%M %p"),
                **template_data,
            }

            # Add manager data if provided
            if manager:
                print("📧 EMAIL_SERVICE_DEBUG: Adding manager data to context...")
                template_context.update(
                    {
                        "manager_name": f"{manager.first_name} {manager.last_name}".strip(),
                        "manager_first_name": manager.first_name,
                        "manager_email": manager.email,
                    }
                )

            print("📧 EMAIL_SERVICE_DEBUG: Final template context:")
            for key, value in template_context.items():
                print(f"📧 EMAIL_SERVICE_DEBUG:   {key}: {value}")

            # Render template
            print("📧 EMAIL_SERVICE_DEBUG: Rendering email template...")
            try:
                subject = template["subject"].format(**template_context)
                print(f"📧 EMAIL_SERVICE_DEBUG: ✅ Subject rendered: {subject}")
            except KeyError as e:
                print(f"📧 EMAIL_SERVICE_DEBUG: ❌ CRITICAL: Subject rendering failed - missing key: {e}")
                raise
            except Exception as e:
                print(f"📧 EMAIL_SERVICE_DEBUG: ❌ CRITICAL: Subject rendering failed: {str(e)}")
                raise

            try:
                html_content = template["html_body"].format(**template_context)
                print(f"📧 EMAIL_SERVICE_DEBUG: ✅ HTML content rendered (length: {len(html_content)})")
            except KeyError as e:
                print(f"📧 EMAIL_SERVICE_DEBUG: ❌ CRITICAL: HTML rendering failed - missing key: {e}")
                raise
            except Exception as e:
                print(f"📧 EMAIL_SERVICE_DEBUG: ❌ CRITICAL: HTML rendering failed: {str(e)}")
                raise

            try:
                text_content = (
                    template.get("text_body", "").format(**template_context)
                    if template.get("text_body")
                    else None
                )
                print(f"📧 EMAIL_SERVICE_DEBUG: ✅ Text content rendered: {text_content is not None}")
            except Exception as e:
                print(f"📧 EMAIL_SERVICE_DEBUG: ⚠️ Text content rendering failed: {str(e)}")
                text_content = None

            # Prepare CC list
            cc_emails = []
            if cc_employees:
                cc_emails = [emp.email for emp in cc_employees if emp.email]
                print(f"📧 EMAIL_SERVICE_DEBUG: CC emails: {cc_emails}")
            else:
                print("📧 EMAIL_SERVICE_DEBUG: No CC emails")

            # Send email
            print(f"📧 EMAIL_SERVICE_DEBUG: Calling send_email method...")
            print(f"📧 EMAIL_SERVICE_DEBUG:   to_email: {to_employee.email}")
            print(f"📧 EMAIL_SERVICE_DEBUG:   subject: {subject}")
            print(f"📧 EMAIL_SERVICE_DEBUG:   html_content length: {len(html_content)}")
            print(f"📧 EMAIL_SERVICE_DEBUG:   text_content: {text_content is not None}")
            print(f"📧 EMAIL_SERVICE_DEBUG:   cc_emails: {cc_emails if cc_emails else 'None'}")

            result = await self.send_email(
                to_email=to_employee.email,
                subject=subject,
                html_content=html_content,
                text_content=text_content,
                cc_emails=cc_emails if cc_emails else None,
            )

            print(f"📧 EMAIL_SERVICE_DEBUG: send_email returned: {result}")
            print("📧 EMAIL_SERVICE_DEBUG: ========== EMAIL SERVICE END ==========")
            return result

        except Exception as e:
            print(f"📧 EMAIL_SERVICE_DEBUG: ❌ EXCEPTION in email service!")
            print(f"📧 EMAIL_SERVICE_DEBUG: Exception type: {type(e).__name__}")
            print(f"📧 EMAIL_SERVICE_DEBUG: Exception message: {str(e)}")
            import traceback
            print(f"📧 EMAIL_SERVICE_DEBUG: Full traceback: {traceback.format_exc()}")
            logger.error(
                f"Failed to send workflow email '{template_name}' to {to_employee.email}: {str(e)}"
            )
            print("📧 EMAIL_SERVICE_DEBUG: ========== EMAIL SERVICE END (ERROR) ==========")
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
    EmailTemplateService.register_template(
        "regularization_request_submitted",
        {
            "subject": "[No Reply] OneInspira - Action Required: Attendance Regularization Request from {employee_name}",
            "html_body": """
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <meta name="color-scheme" content="light dark">
            <style>
                /* Dark and Light mode support */
                @media (prefers-color-scheme: dark) {{
                    .email-container {{ background: #1a1a1a !important; color: #ffffff !important; }}
                    .email-header {{ background: linear-gradient(135deg, #E52E3D 0%, #FF6B6B 100%) !important; }}
                    .email-content {{ background: #2d2d2d !important; color: #ffffff !important; }}
                    .email-table {{ background: #3a3a3a !important; border: 1px solid #555 !important; }}
                    .email-row {{ border-bottom: 1px solid #555 !important; }}
                    .email-label {{ color: #cccccc !important; }}
                    .email-value {{ color: #ffffff !important; }}
                    .email-tip {{ background: #1e3a5f !important; color: #87ceeb !important; }}
                    .email-footer {{ background: #2d2d2d !important; border-top: 1px solid #555 !important; color: #cccccc !important; }}
                }}

                .oneInspira {{
                    font-weight: 600;
                    background: linear-gradient(to right, #E52E3D, #FF6B6B);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                    position: relative;
                    display: inline-block;
                }}
                .oneInspira::after {{
                    content: '';
                    position: absolute;
                    bottom: -2px;
                    left: 0;
                    width: 75%;
                    height: 2px;
                    background: #FFD700;
                }}
            </style>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div class="email-container" style="max-width: 700px; margin: 0 auto; padding: 20px; background: #ffffff;">
                <!-- Header -->
                <div class="email-header" style="background: linear-gradient(135deg, #E52E3D 0%, #FF6B6B 100%); padding: 20px; border-radius: 10px 10px 0 0; margin-bottom: 0;">
                    <h1 style="color: white; margin: 0; font-size: 24px; text-align: center;">
                        Attendance Regularization Request
                    </h1>
                    <p style="color: white; margin: 5px 0 0 0; text-align: center; opacity: 0.9;">
                        Immediate Manager Approval Required
                    </p>
                </div>

                <!-- Main Content -->
                <div class="email-content" style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px; margin-bottom: 20px;">
                        Hi <strong>{manager_name}</strong>,
                    </p>

                    <p style="font-size: 16px; margin-bottom: 25px;">
                        <strong style="color: #E52E3D;">{employee_name}</strong> has submitted an attendance regularization request that requires your immediate attention.
                    </p>

                    <!-- Request Details Table -->
                    <div class="email-table" style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #dee2e6; margin: 25px 0;">
                        <h3 style="margin-top: 0; color: #E52E3D; border-bottom: 2px solid #FFD700; padding-bottom: 10px;">
                            Request Details
                        </h3>
                        <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555; width: 40%;">📅 Regularization Date:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333; font-weight: 600;">{date}</td>
                            </tr>
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">🔍 Reason:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333;">{reason}</td>
                            </tr>
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">📍 Location:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333;">{location}</td>
                            </tr>
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">Submitted On:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333;">{submission_date}</td>
                            </tr>
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">👤 Employee ID:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333; font-family: monospace;">{employee_id}</td>
                            </tr>
                            <tr>
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">💬 Employee Comment:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333; font-style: italic;">{employee_comment}</td>
                            </tr>
                        </table>
                    </div>

                    <!-- Action Buttons -->
                    <div style="text-align: center; margin: 35px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com/" style="background: linear-gradient(135deg, #28a745, #20c997); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(40, 167, 69, 0.3); transition: all 0.3s ease; text-align: center; min-width: 200px;">
                            Review & Take Action on OneInspira
                        </a>
                    </div>

                    <!-- Additional Info -->
                    <div class="email-tip" style="background: #e7f3ff; padding: 15px; border-radius: 5px; margin: 25px 0;">
                        <p style="margin: 0; color: #0056b3; font-size: 14px;">
                            <strong>Tip:</strong> You can approve, reject, or request additional information from the employee through the OneInspira portal.
                        </p>
                    </div>
                </div>

                <!-- Footer -->
                <div class="email-footer" style="text-align: center; padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                    <p style="color: #666; font-size: 14px; margin: 0;">
                        Best regards,<br>
                        <strong class="oneInspira">one</strong><strong>Inspira HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                    <p style="color: #999; font-size: 12px; margin-top: 10px;">
                        © 2025 oneInspira Enterprise Solutions. All rights reserved.
                    </p>
                </div>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        ATTENDANCE REGULARIZATION REQUEST - ACTION REQUIRED

        Hi {manager_name},

        {employee_name} has submitted an attendance regularization request that requires your immediate attention.

        REQUEST DETAILS:
        - 📅 Regularization Date: {date}
        - 🔍 Reason: {reason}
        - 📍 Location: {location}
        - Submitted On: {submission_date}
        - 👤 Employee ID: {employee_id}
        - 💬 Employee Comment: {employee_comment}

        To review and take action, please visit: https://oneinspira.inspiraenterprise.com/

        You can approve, reject, or request additional information from the employee through the OneInspira portal.

        Best regards,
        oneInspira HRMS Team
        """,
        },
    )

    # 2. Comp-Off Request Submitted (To Manager for approval)
    EmailTemplateService.register_template(
        "compoff_request_submitted",
        {
            "subject": "Approval Required: Comp-Off Request from {employee_name}",
            "html_body": """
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
                    <a href="{portal_link}" style="background-color: #28a745; color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; text-align: center; min-width: 180px;">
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
        """,
            "text_body": """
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
        """,
        },
    )

    # 3. Comp-Off Approved Notification (To Employee)
    EmailTemplateService.register_template(
        "compoff_approved",
        {
            "subject": "Comp-Off Request Approved – {work_date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745; background-color: #d4edda; padding: 15px; border-radius: 8px; text-align: center;">Comp-Off Request Approved</h2>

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
                    <p style="margin: 0;"><strong>Important:</strong> Please ensure to utilize the comp-off within <strong>90 days</strong> as per policy.</p>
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
        """,
            "text_body": """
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
        """,
        },
    )

    # 4. Comp-Off Rejected Notification (To Employee)
    EmailTemplateService.register_template(
        "compoff_rejected",
        {
            "subject": "Comp-Off Request Rejected – {work_date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545; background-color: #f8d7da; padding: 15px; border-radius: 8px; text-align: center;">Comp-Off Request Rejected</h2>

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
        """,
            "text_body": """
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
        """,
        },
    )


# Register general notification email templates
def register_notification_templates():
    """Register general notification email templates"""

    # General notification template (for READ notifications)
    EmailTemplateService.register_template(
        "notification_general",
        {
            "subject": "{notification_title}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c5aa0;">{notification_title}</h2>

                <p>Hi <strong>{recipient_first_name}</strong>,</p>

                <p>{notification_message}</p>

                <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #2c5aa0; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #2c5aa0;">Notification Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Category:</strong> {notification_category}</li>
                        <li><strong>Priority:</strong> {notification_priority}</li>
                        <li><strong>Date:</strong> {created_date} at {created_time}</li>
                    </ul>
                </div>


                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong><span class="font-semibold bg-gradient-to-r from-[#E52E3D] to-[#FF6B6B] bg-clip-text text-transparent relative inline-block">one<span class="absolute -bottom-1 left-0 w-3/4 h-0.5 bg-[#FFD700]"></span></span>Inspira HRMS Team</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {recipient_first_name},

        {notification_message}

        Details:
        - Category: {notification_category}
        - Priority: {notification_priority}
        - Date: {created_date} at {created_time}

        Best regards,
        oneInspira HRMS Team
        """,
        },
    )

    # Action notification template
    EmailTemplateService.register_template(
        "notification_attendance_regularization",
        {
            "subject": "Action Required: {notification_title}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #e74c3c; background-color: #f8d7da; padding: 15px; border-radius: 8px; text-align: center;">Action Required</h2>

                <p>Hi <strong>{recipient_first_name}</strong>,</p>

                <p>{notification_message}</p>

                <div style="background-color: #fee; padding: 15px; border-left: 4px solid #e74c3c; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #e74c3c;">Action Required:</h3>
                    <p style="margin: 0;"><strong>{notification_title}</strong></p>
                    <p style="margin: 5px 0 0 0; font-size: 14px;">Priority: <strong>{notification_priority}</strong></p>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="{action_url}" style="background-color: #e74c3c; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block; font-weight: bold;">
                        {action_text}
                    </a>
                </div>


                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong><span class="font-semibold bg-gradient-to-r from-[#E52E3D] to-[#FF6B6B] bg-clip-text text-transparent relative inline-block">one<span class="absolute -bottom-1 left-0 w-3/4 h-0.5 bg-[#FFD700]"></span></span>Inspira HRMS Team</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {recipient_first_name},

        ACTION REQUIRED: {notification_title}

        {notification_message}

        Priority: {notification_priority}

        Take action here: {action_url}

        Best regards,
        oneInspira HRMS Team
        """,
        },
    )

    # System announcement template
    EmailTemplateService.register_template(
        "notification_system",
        {
            "subject": "System Update: {notification_title}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #17a2b8; background-color: #d1ecf1; padding: 15px; border-radius: 8px; text-align: center;">System Notification</h2>

                <p>Hi <strong>{recipient_first_name}</strong>,</p>

                <p>{notification_message}</p>

                <div style="background-color: #d1ecf1; padding: 15px; border-left: 4px solid #17a2b8; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #0c5460;">{notification_title}</h3>
                    <p style="margin: 5px 0 0 0; font-size: 14px;">Date: {created_date} at {created_time}</p>
                </div>


                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong>HRMS System</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {recipient_first_name},

        SYSTEM NOTIFICATION: {notification_title}

        {notification_message}

        Date: {created_date} at {created_time}


        Best regards,
        HRMS System
        """,
        },
    )

    # HR announcement template
    EmailTemplateService.register_template(
        "notification_hr_announcement",
        {
            "subject": "HR Announcement: {notification_title}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745; background-color: #d4edda; padding: 15px; border-radius: 8px; text-align: center;">HR Announcement</h2>

                <p>Hi <strong>{recipient_first_name}</strong>,</p>

                <p>{notification_message}</p>

                <div style="background-color: #d4edda; padding: 15px; border-left: 4px solid #28a745; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #155724;">{notification_title}</h3>
                    <p style="margin: 5px 0 0 0; font-size: 14px;">Posted: {created_date}</p>
                </div>


                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong>HR Department</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {recipient_first_name},

        HR ANNOUNCEMENT: {notification_title}

        {notification_message}

        Posted: {created_date}


        Best regards,
        HR Department
        """,
        },
    )

    # Quick templates for other categories
    categories = [
        ("notification_comp_off", "Comp-Off Notification", "#fd7e14"),
        ("notification_leave_application", "Leave Application", "#6f42c1"),
        ("notification_shift_management", "Shift Management", "#20c997"),
        ("notification_roster_update", "Roster Update", "#6c757d"),
        ("notification_shift_reminder", "Shift Reminder", "#ffc107"),
        ("notification_performance", "Performance Review", "#e83e8c"),
        ("notification_reimbursement", "Reimbursement", "#17a2b8"),
    ]

    for template_name, display_name, color in categories:
        EmailTemplateService.register_template(
            template_name,
            {
                "subject": f"{display_name}: {{notification_title}}",
                "html_body": f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2 style="color: {color};">{{notification_title}}</h2>

                    <p>Hi <strong>{{recipient_first_name}}</strong>,</p>

                    <p>{{notification_message}}</p>

                    <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid {color}; margin: 20px 0;">
                        <h3 style="margin-top: 0; color: {color};">{display_name} Details:</h3>
                        <ul style="margin: 10px 0;">
                            <li><strong>Priority:</strong> {{notification_priority}}</li>
                            <li><strong>Date:</strong> {{created_date}} at {{created_time}}</li>
                        </ul>
                    </div>

                    {{{{action_url and action_url != '#' and f'''
                    <div style="text-align: center; margin: 30px 0;">
                        <a href="{{action_url}}" style="background-color: {color}; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block;">
                            {{action_text}}
                        </a>
                    </div>
                    ''' or ''}}}}

                    <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                    <p style="color: #666; font-size: 14px;">
                        Best regards,<br>
                        <strong>HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                </div>
            </body>
            </html>
            """,
                "text_body": f"""
            Hi {{recipient_first_name}},

            {display_name.upper()}: {{notification_title}}

            {{notification_message}}

            Priority: {{notification_priority}}
            Date: {{created_date}} at {{created_time}}

            {{{{action_url and action_url != '#' and f'Take action: {{action_url}}' or ''}}}}

            Best regards,
            HRMS Team
            """,
            },
        )


# Initialize templates on module load
register_workflow_templates()

# Register general notification templates
def register_notification_templates():
    """Register general notification email templates"""

    EmailTemplateService.register_template(
        "notification_general",
        {
            "subject": "Notification: {notification_title}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2c5aa0;">{notification_title}</h2>

                <p>Hi <strong>{recipient_first_name}</strong>,</p>

                <p>{notification_message}</p>

                <div style="background-color: #f8f9fa; padding: 15px; border-left: 4px solid #2c5aa0; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #2c5aa0;">Details:</h3>
                    <ul style="margin: 10px 0;">
                        <li><strong>Category:</strong> {notification_category}</li>
                        <li><strong>Priority:</strong> {notification_priority}</li>
                        <li><strong>Date:</strong> {created_date} at {created_time}</li>
                    </ul>
                </div>

                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong><span class="font-semibold bg-gradient-to-r from-[#E52E3D] to-[#FF6B6B] bg-clip-text text-transparent relative inline-block">one<span class="absolute -bottom-1 left-0 w-3/4 h-0.5 bg-[#FFD700]"></span></span>Inspira HRMS Team</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {recipient_first_name},

        {notification_message}

        Details:
        - Category: {notification_category}
        - Priority: {notification_priority}
        - Date: {created_date} at {created_time}

        Best regards,
        oneInspira HRMS Team
        """,
        },
    )

    # 5. Regularization Request Approved (To Employee)
    EmailTemplateService.register_template(
        "regularization_approved",
        {
            "subject": "[No Reply] OneInspira - Regularization Request Approved - {date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #28a745; background-color: #d4edda; padding: 15px; border-radius: 8px; text-align: center;">Regularization Request Approved</h2>

                <p>Hi <strong>{employee_name}</strong>,</p>

                <p>Great news! Your regularization request has been <strong style="color: #28a745;">approved</strong> by your manager.</p>

                <div style="background-color: #d4edda; padding: 20px; border-left: 4px solid #28a745; margin: 20px 0; border-radius: 5px;">
                    <h3 style="margin-top: 0; color: #155724;">Approved Request Details</h3>
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr style="border-bottom: 1px solid #c3e6cb;">
                            <td style="padding: 8px 0; font-weight: bold; width: 40%;">Date:</td>
                            <td style="padding: 8px 0;">{date}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #c3e6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Reason:</td>
                            <td style="padding: 8px 0;">{reason}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #c3e6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Location:</td>
                            <td style="padding: 8px 0;">{location}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #c3e6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Approved By:</td>
                            <td style="padding: 8px 0;">{manager_name}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #c3e6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Your Comment:</td>
                            <td style="padding: 8px 0; font-style: italic;">{employee_comment}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #c3e6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Approved On:</td>
                            <td style="padding: 8px 0;">{approval_date}</td>
                        </tr>
                        <tr>
                            <td style="padding: 8px 0; font-weight: bold;">Manager's Note:</td>
                            <td style="padding: 8px 0; font-style: italic;">{decision_reason}</td>
                        </tr>
                    </table>
                </div>

                <div style="background-color: #fff3cd; padding: 15px; border-left: 4px solid #ffc107; margin: 20px 0; border-radius: 5px;">
                    <p style="margin: 0; font-size: 14px; color: #856404;">
                        <strong>Note:</strong> Your attendance record has been updated automatically. The regularized punch times are now reflected in your timesheet.
                    </p>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="https://oneinspira.inspiraenterprise.com/" style="background: linear-gradient(135deg, #28a745, #20c997); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(40, 167, 69, 0.3); transition: all 0.3s ease; text-align: center; min-width: 200px;">
                        Review on OneInspira
                    </a>
                </div>

                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong><span class="font-semibold bg-gradient-to-r from-[#E52E3D] to-[#FF6B6B] bg-clip-text text-transparent relative inline-block">one<span class="absolute -bottom-1 left-0 w-3/4 h-0.5 bg-[#FFD700]"></span></span>Inspira HRMS Team</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {employee_name},

        Great news! Your regularization request has been APPROVED by your manager.

        Approved Request Details:
        - Date: {date}
        - Reason: {reason}
        - Location: {location}
        - Your Comment: {employee_comment}
        - Approved By: {manager_name}
        - Approved On: {approval_date}
        - Manager's Note: {decision_reason}

        Note: Your attendance record has been updated automatically. The regularized punch times are now reflected in your timesheet.

        Review on OneInspira: https://oneinspira.inspiraenterprise.com/

        Best regards,
        oneInspira HRMS Team
        """,
        },
    )

    # 6. Regularization Request Rejected (To Employee)
    EmailTemplateService.register_template(
        "regularization_rejected",
        {
            "subject": "[No Reply] OneInspira - Regularization Request Rejected - {date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #dc3545; background-color: #f8d7da; padding: 15px; border-radius: 8px; text-align: center;">Regularization Request Rejected</h2>

                <p>Hi <strong>{employee_name}</strong>,</p>

                <p>We regret to inform you that your regularization request has been <strong style="color: #dc3545;">rejected</strong> by your manager.</p>

                <div style="background-color: #f8d7da; padding: 20px; border-left: 4px solid #dc3545; margin: 20px 0; border-radius: 5px;">
                    <h3 style="margin-top: 0; color: #721c24;">Rejected Request Details</h3>
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr style="border-bottom: 1px solid #f5c6cb;">
                            <td style="padding: 8px 0; font-weight: bold; width: 40%;">Date:</td>
                            <td style="padding: 8px 0;">{date}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f5c6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Reason:</td>
                            <td style="padding: 8px 0;">{reason}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f5c6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Location:</td>
                            <td style="padding: 8px 0;">{location}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f5c6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Rejected By:</td>
                            <td style="padding: 8px 0;">{manager_name}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f5c6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Your Comment:</td>
                            <td style="padding: 8px 0; font-style: italic;">{employee_comment}</td>
                        </tr>
                        <tr style="border-bottom: 1px solid #f5c6cb;">
                            <td style="padding: 8px 0; font-weight: bold;">Rejected On:</td>
                            <td style="padding: 8px 0;">{rejection_date}</td>
                        </tr>
                        <tr>
                            <td style="padding: 8px 0; font-weight: bold;">Rejection Reason:</td>
                            <td style="padding: 8px 0; font-style: italic; color: #721c24; font-weight: bold;">{decision_reason}</td>
                        </tr>
                    </table>
                </div>

                <div style="background-color: #d1ecf1; padding: 15px; border-left: 4px solid #17a2b8; margin: 20px 0; border-radius: 5px;">
                    <p style="margin: 0; font-size: 14px; color: #0c5460;">
                        <strong>Next Steps:</strong> If you believe this rejection was made in error, please discuss with your manager or submit a new request with additional clarification.
                    </p>
                </div>

                <div style="text-align: center; margin: 30px 0;">
                    <a href="https://oneinspira.inspiraenterprise.com/" style="background: linear-gradient(135deg, #28a745, #20c997); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(40, 167, 69, 0.3); transition: all 0.3s ease; text-align: center; min-width: 200px;">
                        Review on OneInspira
                    </a>
                </div>

                <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                <p style="color: #666; font-size: 14px;">
                    Best regards,<br>
                    <strong><span class="font-semibold bg-gradient-to-r from-[#E52E3D] to-[#FF6B6B] bg-clip-text text-transparent relative inline-block">one<span class="absolute -bottom-1 left-0 w-3/4 h-0.5 bg-[#FFD700]"></span></span>Inspira HRMS Team</strong><br>
                    <em>This is an automated notification. Please do not reply to this email.</em>
                </p>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {employee_name},

        We regret to inform you that your regularization request has been REJECTED by your manager.

        Rejected Request Details:
        - Date: {date}
        - Reason: {reason}
        - Location: {location}
        - Your Comment: {employee_comment}
        - Rejected By: {manager_name}
        - Rejected On: {rejection_date}
        - Rejection Reason: {decision_reason}

        Next Steps: If you believe this rejection was made in error, please discuss with your manager or submit a new request with additional clarification.

        Review on OneInspira: https://oneinspira.inspiraenterprise.com/

        Best regards,
        oneInspira HRMS Team
        """,
        },
    )

    # 7. Regularization Revocation Request Submitted (To Manager)
    EmailTemplateService.register_template(
        "regularization_revocation_submitted",
        {
            "subject": "[No Reply] OneInspira - Action Required: Revocation Request from {employee_name}",
            "html_body": """
        <html>
        <head>
            <style>
                .oneInspira {
                    font-weight: 600;
                    background: linear-gradient(to right, #E52E3D, #FF6B6B);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                    position: relative;
                    display: inline-block;
                }
            </style>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div style="max-width: 700px; margin: 0 auto; padding: 20px; background: #ffffff;">
                <div style="background: linear-gradient(135deg, #E52E3D 0%, #FF6B6B 100%); padding: 20px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">Revocation Request</h1>
                    <p style="color: white; margin: 5px 0 0 0; opacity: 0.9;">Action Required: Manager Approval</p>
                </div>
                <div style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px;">Hi <strong>{manager_name}</strong>,</p>
                    <p><strong>{employee_name}</strong> has submitted a request to <strong>REVOKE</strong> their approved regularization for <strong>{date}</strong>.</p>
                    <div style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #dee2e6; margin: 25px 0;">
                        <h3 style="margin-top: 0; color: #E52E3D; border-bottom: 2px solid #FFD700; padding-bottom: 10px;">Request Details</h3>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 12px 0; font-weight: bold; width: 40%;">Regularization Date:</td><td style="padding: 12px 0;">{date}</td></tr>
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 12px 0; font-weight: bold;">Submitted On:</td><td style="padding: 12px 0;">{submission_date}</td></tr>
                            <tr><td style="padding: 12px 0; font-weight: bold;">Employee ID:</td><td style="padding: 12px 0;">{employee_id}</td></tr>
                        </table>
                    </div>
                    <div style="text-align: center; margin: 35px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com/" style="background: linear-gradient(135deg, #28a745, #20c997); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold;">Review on OneInspira</a>
                    </div>
                </div>
                <div style="text-align: center; padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                    <p style="color: #666; font-size: 14px; margin: 0;">Best regards,<br><strong class="oneInspira">one</strong><strong>Inspira HRMS Team</strong></p>
                </div>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        REVOCATION REQUEST - ACTION REQUIRED
        Hi {manager_name},
        {employee_name} has submitted a request to REVOKE their approved regularization for {date}.
        Review on OneInspira: https://oneinspira.inspiraenterprise.com/
        """,
        },
    )

    # 8. Regularization Revocation Approved (To Employee)
    EmailTemplateService.register_template(
        "regularization_revocation_approved",
        {
            "subject": "[No Reply] OneInspira - Revocation Request Approved - {date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="margin: 0; font-size: 24px;">Revocation Approved</h1>
                    <p style="margin: 10px 0 0 0;">Your regularization has been successfully revoked</p>
                </div>
                <div style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p>Hi <strong>{employee_name}</strong>,</p>
                    <p>Your request to revoke the regularization for <strong>{date}</strong> has been <strong>approved</strong>.</p>
                    <div style="background: white; padding: 20px; border-radius: 8px; border-left: 4px solid #28a745; margin: 20px 0;">
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; font-weight: bold; width: 40%;">Date:</td><td style="padding: 8px 0;">{date}</td></tr>
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; font-weight: bold;">Approved By:</td><td style="padding: 8px 0;">{manager_name}</td></tr>
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; font-weight: bold;">Approved On:</td><td style="padding: 8px 0;">{approval_date}</td></tr>
                            <tr><td style="padding: 8px 0; font-weight: bold;">Manager Note:</td><td style="padding: 8px 0;">{decision_reason}</td></tr>
                        </table>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {employee_name},
        Your revocation request for {date} has been APPROVED by {manager_name}.
        """,
        },
    )

    # 9. Regularization Revocation Rejected (To Employee)
    EmailTemplateService.register_template(
        "regularization_revocation_rejected",
        {
            "subject": "[No Reply] OneInspira - Revocation Request Rejected - {date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #dc3545 0%, #ff6b6b 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="margin: 0; font-size: 24px;">Revocation Rejected</h1>
                    <p style="margin: 10px 0 0 0;">Your regularization remains in its current state</p>
                </div>
                <div style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p>Hi <strong>{employee_name}</strong>,</p>
                    <p>Your request to revoke the regularization for <strong>{date}</strong> was <strong>rejected</strong>.</p>
                    <div style="background: white; padding: 20px; border-radius: 8px; border-left: 4px solid #dc3545; margin: 20px 0;">
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; font-weight: bold; width: 40%;">Date:</td><td style="padding: 8px 0;">{date}</td></tr>
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; font-weight: bold;">Rejected By:</td><td style="padding: 8px 0;">{manager_name}</td></tr>
                            <tr style="border-bottom: 1px solid #eee;"><td style="padding: 8px 0; font-weight: bold;">Rejected On:</td><td style="padding: 8px 0;">{rejection_date}</td></tr>
                            <tr><td style="padding: 8px 0; font-weight: bold;">Rejection Reason:</td><td style="padding: 8px 0; color: #dc3545;">{decision_reason}</td></tr>
                        </table>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """,
            "text_body": """
        Hi {employee_name},
        Your revocation request for {date} was REJECTED by {manager_name}.
        Reason: {decision_reason}
        """,
        },
    )

    # HR Punch Override Templates
    EmailTemplateService.register_template(
        "hr_override_request_submitted",
        {
            "subject": "Action Required: Punch Override Request for {employee_name}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="margin: 0; font-size: 28px;">⏰ Punch Override Request</h1>
                    <p style="margin: 10px 0 0 0; font-size: 16px; opacity: 0.9;">Action Required</p>
                </div>

                <div style="background-color: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px; margin-top: 0;">Hi <strong>{manager_name}</strong>,</p>

                    <p style="font-size: 15px;">HR has submitted a punch time override request for your approval.</p>

                    <div style="background-color: white; padding: 20px; border-radius: 8px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                        <h3 style="margin-top: 0; color: #667eea; border-bottom: 2px solid #667eea; padding-bottom: 10px;">Request Details</h3>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold; width: 40%;">Employee:</td>
                                <td style="padding: 12px 0;">{employee_name} ({employee_code})</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Date:</td>
                                <td style="padding: 12px 0;">{date}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Proposed Punch In:</td>
                                <td style="padding: 12px 0; color: #28a745; font-weight: bold;">{proposed_punch_in}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Proposed Punch Out:</td>
                                <td style="padding: 12px 0; color: #dc3545; font-weight: bold;">{proposed_punch_out}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Submitted By:</td>
                                <td style="padding: 12px 0;">{hr_user_name} (HR)</td>
                            </tr>
                            <tr>
                                <td style="padding: 12px 0; font-weight: bold; vertical-align: top;">Reason:</td>
                                <td style="padding: 12px 0; font-style: italic;">{override_reason}</td>
                            </tr>
                        </table>
                    </div>

                    <div style="text-align: center; margin: 30px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com{portal_link}" style="background: linear-gradient(135deg, #667eea, #764ba2); color: white; padding: 15px 40px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4); transition: all 0.3s ease;">
                            Review & Approve Request
                        </a>
                    </div>

                    <div style="background-color: #fff3cd; padding: 15px; border-left: 4px solid #ffc107; margin: 20px 0; border-radius: 5px;">
                        <p style="margin: 0; font-size: 14px; color: #856404;">
                            <strong>⚠️ Action Required:</strong> Please review and approve or reject this request at your earliest convenience.
                        </p>
                    </div>

                    <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                    <p style="color: #666; font-size: 14px;">
                        Best regards,<br>
                        <strong>oneInspira HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                </div>
            </div>
        </body>
        </html>
            """,
            "text_body": """
Hi {manager_name},

HR has submitted a punch time override request for your approval.

Request Details:
- Employee: {employee_name} ({employee_code})
- Date: {date}
- Proposed Punch In: {proposed_punch_in}
- Proposed Punch Out: {proposed_punch_out}
- Submitted By: {hr_user_name} (HR)
- Reason: {override_reason}

Please review and approve or reject this request at your earliest convenience.

Review Request: https://oneinspira.inspiraenterprise.com{portal_link}

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    EmailTemplateService.register_template(
        "hr_override_approved",
        {
            "subject": "[No Reply] Punch Override Approved for {date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="margin: 0; font-size: 28px;">✅ Override Approved</h1>
                    <p style="margin: 10px 0 0 0; font-size: 16px; opacity: 0.9;">Your punch times have been updated</p>
                </div>

                <div style="background-color: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px; margin-top: 0;">Hi <strong>{employee_name}</strong>,</p>

                    <p style="font-size: 15px;">Good news! Your manager has approved the punch time override request submitted by HR.</p>

                    <div style="background-color: white; padding: 20px; border-radius: 8px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                        <h3 style="margin-top: 0; color: #28a745; border-bottom: 2px solid #28a745; padding-bottom: 10px;">Approved Times</h3>
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold; width: 40%;">Date:</td>
                                <td style="padding: 12px 0;">{date}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Punch In:</td>
                                <td style="padding: 12px 0; color: #28a745; font-weight: bold;">{approved_punch_in}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Punch Out:</td>
                                <td style="padding: 12px 0; color: #28a745; font-weight: bold;">{approved_punch_out}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Approved By:</td>
                                <td style="padding: 12px 0;">{manager_name}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Approved On:</td>
                                <td style="padding: 12px 0;">{approved_date}</td>
                            </tr>
                            <tr>
                                <td style="padding: 12px 0; font-weight: bold; vertical-align: top;">Manager's Note:</td>
                                <td style="padding: 12px 0; font-style: italic;">{decision_reason}</td>
                            </tr>
                        </table>
                    </div>

                    <div style="text-align: center; margin: 30px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com{portal_link}" style="background: linear-gradient(135deg, #28a745, #20c997); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(40, 167, 69, 0.3);">
                            View Attendance Record
                        </a>
                    </div>

                    <hr style="border: none; border-top: 1px solid #eee; margin: 30px 0;">

                    <p style="color: #666; font-size: 14px;">
                        Best regards,<br>
                        <strong>oneInspira HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                </div>
            </div>
        </body>
        </html>
            """,
            "text_body": """
Hi {employee_name},

Good news! Your manager has approved the punch time override request submitted by HR.

Approved Times:
- Date: {date}
- Punch In: {approved_punch_in}
- Punch Out: {approved_punch_out}
- Approved By: {manager_name}
- Approved On: {approved_date}
- Manager's Note: {decision_reason}

View Attendance Record: https://oneinspira.inspiraenterprise.com{portal_link}

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    EmailTemplateService.register_template(
        "hr_override_approved_hr",
        {
            "subject": "[No Reply] Override Request Approved - {employee_name}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <p>Hi <strong>{hr_user_name}</strong>,</p>
                <p>The manager has approved your punch time override request for <strong>{employee_name} ({employee_code})</strong> on {date}.</p>
                <p><strong>Approved Times:</strong><br>
                Punch In: {approved_punch_in}<br>
                Punch Out: {approved_punch_out}</p>
                <p><strong>Manager's Note:</strong> {decision_reason}</p>
                <p style="color: #666; font-size: 14px;">Best regards,<br>oneInspira HRMS Team</p>
            </div>
        </body>
        </html>
            """,
            "text_body": """
Hi {hr_user_name},

The manager has approved your punch time override request for {employee_name} ({employee_code}) on {date}.

Approved Times:
- Punch In: {approved_punch_in}
- Punch Out: {approved_punch_out}

Manager's Note: {decision_reason}

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    EmailTemplateService.register_template(
        "hr_override_rejected",
        {
            "subject": "❌ Override Request Rejected - {employee_name}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background: linear-gradient(135deg, #dc3545 0%, #c82333 100%); color: white; padding: 30px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="margin: 0; font-size: 28px;">❌ Override Request Rejected</h1>
                </div>

                <div style="background-color: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px; margin-top: 0;">Hi <strong>{hr_user_name}</strong>,</p>

                    <p style="font-size: 15px;">The manager has rejected your punch time override request for <strong>{employee_name} ({employee_code})</strong>.</p>

                    <div style="background-color: white; padding: 20px; border-radius: 8px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold; width: 40%;">Date:</td>
                                <td style="padding: 12px 0;">{date}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Proposed Punch In:</td>
                                <td style="padding: 12px 0;">{proposed_punch_in}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Proposed Punch Out:</td>
                                <td style="padding: 12px 0;">{proposed_punch_out}</td>
                            </tr>
                            <tr style="border-bottom: 1px solid #e9ecef;">
                                <td style="padding: 12px 0; font-weight: bold;">Rejected By:</td>
                                <td style="padding: 12px 0;">{manager_name}</td>
                            </tr>
                            <tr>
                                <td style="padding: 12px 0; font-weight: bold; vertical-align: top;">Rejection Reason:</td>
                                <td style="padding: 12px 0; font-style: italic; color: #dc3545; font-weight: bold;">{decision_reason}</td>
                            </tr>
                        </table>
                    </div>

                    <p style="color: #666; font-size: 14px;">
                        Best regards,<br>
                        <strong>oneInspira HRMS Team</strong>
                    </p>
                </div>
            </div>
        </body>
        </html>
            """,
            "text_body": """
Hi {hr_user_name},

The manager has rejected your punch time override request for {employee_name} ({employee_code}).

Request Details:
- Date: {date}
- Proposed Punch In: {proposed_punch_in}
- Proposed Punch Out: {proposed_punch_out}
- Rejected By: {manager_name}
- Rejection Reason: {decision_reason}

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    EmailTemplateService.register_template(
        "hr_override_rejected_employee",
        {
            "subject": "Punch Override Request Update - {date}",
            "html_body": """
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <p>Hi <strong>{employee_name}</strong>,</p>
                <p>This is to inform you that a punch time override request submitted by HR for {date} was not approved by your manager.</p>
                <p>No changes have been made to your attendance record.</p>
                <p style="color: #666; font-size: 14px;">Best regards,<br>oneInspira HRMS Team</p>
            </div>
        </body>
        </html>
            """,
            "text_body": """
Hi {employee_name},

This is to inform you that a punch time override request submitted by HR for {date} was not approved by your manager.

No changes have been made to your attendance record.

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    # Approval Reminder Template
    EmailTemplateService.register_template(
        "approval_reminder",
        {
            "subject": "[No Reply] OneInspira - Action Required: Pending Approvals Reminder",
            "html_body": """
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <meta name="color-scheme" content="light dark">
            <style>
                @media (prefers-color-scheme: dark) {{
                    .email-container {{ background: #1a1a1a !important; color: #ffffff !important; }}
                    .email-header {{ background: linear-gradient(135deg, #E52E3D 0%, #FF6B6B 100%) !important; }}
                    .email-content {{ background: #2d2d2d !important; color: #ffffff !important; }}
                    .email-table {{ background: #3a3a3a !important; border: 1px solid #555 !important; }}
                    .email-row {{ border-bottom: 1px solid #555 !important; }}
                    .email-label {{ color: #cccccc !important; }}
                    .email-value {{ color: #ffffff !important; }}
                    .email-tip {{ background: #1e3a5f !important; color: #87ceeb !important; }}
                    .email-footer {{ background: #2d2d2d !important; border-top: 1px solid #555 !important; color: #cccccc !important; }}
                }}
                .oneInspira {{
                    font-weight: 600;
                    background: linear-gradient(to right, #E52E3D, #FF6B6B);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                    position: relative;
                    display: inline-block;
                }}
                .oneInspira::after {{
                    content: '';
                    position: absolute;
                    bottom: -2px;
                    left: 0;
                    width: 75%;
                    height: 2px;
                    background: #FFD700;
                }}
            </style>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div class="email-container" style="max-width: 700px; margin: 0 auto; padding: 20px; background: #ffffff;">
                <div class="email-header" style="background: linear-gradient(135deg, #E52E3D 0%, #FF6B6B 100%); padding: 20px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">Approval Reminder</h1>
                    <p style="color: white; margin: 5px 0 0 0; opacity: 0.9;">Action Required: Pending Requests > 5 Days</p>
                </div>
                <div class="email-content" style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px;">Hi <strong>{manager_name}</strong>,</p>
                    <p>This is a reminder that you have pending requests waiting for your decision in the <strong>oneInspira</strong> portal.</p>
                    
                    <div class="email-table" style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #dee2e6; margin: 25px 0;">
                        <h3 style="margin-top: 0; color: #E52E3D; border-bottom: 2px solid #FFD700; padding-bottom: 10px;">Summary</h3>
                        <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555; width: 40%;">📊 Pending Requests:</td>
                                <td class="email-value" style="padding: 12px 0; color: #E52E3D; font-weight: 600; font-size: 18px;">{pending_count}</td>
                            </tr>
                            <tr>
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">⏳ Aging Threshold:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333; font-weight: 600;">5+ Days</td>
                            </tr>
                        </table>
                    </div>

                    <div style="text-align: center; margin: 35px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com/approvals/inbox" style="background: linear-gradient(135deg, #28a745, #20c997); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(40, 167, 69, 0.3); text-align: center; min-width: 200px;">
                            Review & Take Action
                        </a>
                    </div>

                    <div class="email-tip" style="background: #e7f3ff; padding: 15px; border-radius: 5px; margin: 25px 0;">
                        <p style="margin: 0; color: #0056b3; font-size: 14px;">
                            <strong>Tip:</strong> Timely approvals help your team members manage their attendance, leaves, and other workflow tasks effectively.
                        </p>
                    </div>
                </div>
                <div class="email-footer" style="text-align: center; padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                    <p style="color: #666; font-size: 14px; margin: 0;">
                        Best regards,<br>
                        <strong class="oneInspira">one</strong><strong>Inspira HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                    <p style="color: #999; font-size: 12px; margin-top: 10px;">
                        © 2025 oneInspira Enterprise Solutions. All rights reserved.
                    </p>
                </div>
            </div>
        </body>
        </html>
            """,
            "text_body": """
APPROVAL REMINDER - ACTION REQUIRED

Hi {manager_name},

This is a reminder that you have {pending_count} pending request(s) waiting for your approval in the OneInspira portal.

Some of these requests have been pending for more than 5 days. Please review them at your earliest convenience to ensure smooth workflow processing.

View Pending Approvals: https://oneinspira.inspiraenterprise.com/approvals/inbox

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    # Missing Punch Template
    EmailTemplateService.register_template(
        "missing_punch_notification",
        {
            "subject": "[No Reply] OneInspira - ALERT: Missing Punch Record for {date}",
            "html_body": """
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <meta name="color-scheme" content="light dark">
            <style>
                @media (prefers-color-scheme: dark) {{
                    .email-container {{ background: #1a1a1a !important; color: #ffffff !important; }}
                    .email-header {{ background: linear-gradient(135deg, #E52E3D 0%, #FF6B6B 100%) !important; }}
                    .email-content {{ background: #2d2d2d !important; color: #ffffff !important; }}
                    .email-table {{ background: #3a3a3a !important; border: 1px solid #555 !important; }}
                    .email-row {{ border-bottom: 1px solid #555 !important; }}
                    .email-label {{ color: #cccccc !important; }}
                    .email-value {{ color: #ffffff !important; }}
                    .email-tip {{ background: #1e3a5f !important; color: #87ceeb !important; }}
                    .email-footer {{ background: #2d2d2d !important; border-top: 1px solid #555 !important; color: #cccccc !important; }}
                }}
                .oneInspira {{
                    font-weight: 600;
                    background: linear-gradient(to right, #E52E3D, #FF6B6B);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                    position: relative;
                    display: inline-block;
                }}
                .oneInspira::after {{
                    content: '';
                    position: absolute;
                    bottom: -2px;
                    left: 0;
                    width: 75%;
                    height: 2px;
                    background: #FFD700;
                }}
            </style>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div class="email-container" style="max-width: 700px; margin: 0 auto; padding: 20px; background: #ffffff;">
                <div class="email-header" style="background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%); padding: 20px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">Attendance Alert</h1>
                    <p style="color: white; margin: 5px 0 0 0; opacity: 0.9;">Missing Punch Recorded</p>
                </div>
                <div class="email-content" style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px;">Hi <strong>{employee_name}</strong>,</p>
                    <p>Our records show that you were scheduled for a shift on <strong>{date}</strong>, but no punch-in or punch-out events were recorded.</p>
                    
                    <div class="email-table" style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #dee2e6; margin: 25px 0;">
                        <h3 style="margin-top: 0; color: #1e3c72; border-bottom: 2px solid #FFD700; padding-bottom: 10px;">Shift Details</h3>
                        <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555; width: 40%;">📅 Date:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333; font-weight: bold;">{date}</td>
                            </tr>
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">⏰ Assigned Shift:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333;">{shift_name} ({shift_time})</td>
                            </tr>
                            <tr>
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">📌 Status:</td>
                                <td class="email-value" style="padding: 12px 0; color: #d9534f; font-weight: bold;">MISSING PUNCH</td>
                            </tr>
                        </table>
                    </div>

                    <div style="text-align: center; margin: 35px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com/attendance/regularization" style="background: linear-gradient(135deg, #1e3c72, #2a5298); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(30, 60, 114, 0.3); text-align: center; min-width: 200px;">
                            Regularize Now
                        </a>
                    </div>

                    <div class="email-tip" style="background: #fff3cd; padding: 15px; border-radius: 5px; margin: 25px 0;">
                        <p style="margin: 0; color: #856404; font-size: 14px;">
                            <strong>Note:</strong> If you did work on this day, please submit a regularization request immediately to avoid being marked as absent. If you were on leave, please ensure your leave request is submitted and approved.
                        </p>
                    </div>
                </div>
                <div class="email-footer" style="text-align: center; padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                    <p style="color: #666; font-size: 14px; margin: 0;">
                        Best regards,<br>
                        <strong class="oneInspira">one</strong><strong>Inspira HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                    <p style="color: #999; font-size: 12px; margin-top: 10px;">
                        © 2025 oneInspira Enterprise Solutions. All rights reserved.
                    </p>
                </div>
            </div>
        </body>
        </html>
            """,
            "text_body": """
MISSING PUNCH ALERT - OneInspira

Hi {employee_name},

Our records show that you were scheduled for a shift on {date}, but no punch events were recorded.

Shift: {shift_name} ({shift_time})
Status: MISSING PUNCH

If you worked on this day, please regularize your attendance immediately: 
https://oneinspira.inspiraenterprise.com/attendance/regularization

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    # Late Punch In Reminder Template
    EmailTemplateService.register_template(
        "late_punch_reminder",
        {
            "subject": "[No Reply] OneInspira - REMINDER: Please Record Your Punch In",
            "html_body": """
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <meta name="color-scheme" content="light dark">
            <style>
                @media (prefers-color-scheme: dark) {{
                    .email-container {{ background: #1a1a1a !important; color: #ffffff !important; }}
                    .email-header {{ background: linear-gradient(135deg, #f0ad4e 0%, #eea236 100%) !important; }}
                    .email-content {{ background: #2d2d2d !important; color: #ffffff !important; }}
                    .email-table {{ background: #3a3a3a !important; border: 1px solid #555 !important; }}
                    .email-row {{ border-bottom: 1px solid #555 !important; }}
                    .email-label {{ color: #cccccc !important; }}
                    .email-value {{ color: #ffffff !important; }}
                    .email-footer {{ background: #2d2d2d !important; border-top: 1px solid #555 !important; color: #cccccc !important; }}
                }}
                .oneInspira {{
                    font-weight: 600;
                    background: linear-gradient(to right, #E52E3D, #FF6B6B);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                    position: relative;
                    display: inline-block;
                }}
                .oneInspira::after {{
                    content: '';
                    position: absolute;
                    bottom: -2px;
                    left: 0;
                    width: 75%;
                    height: 2px;
                    background: #FFD700;
                }}
            </style>
        </head>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333; margin: 0; padding: 0;">
            <div class="email-container" style="max-width: 700px; margin: 0 auto; padding: 20px; background: #ffffff;">
                <div class="email-header" style="background: linear-gradient(135deg, #f0ad4e 0%, #eea236 100%); padding: 20px; border-radius: 10px 10px 0 0; text-align: center;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">Punch In Reminder</h1>
                    <p style="color: white; margin: 5px 0 0 0; opacity: 0.9;">Scheduled Shift Started > 1 Hour Ago</p>
                </div>
                <div class="email-content" style="background: #f8f9fa; padding: 25px; border-radius: 0 0 10px 10px;">
                    <p style="font-size: 16px;">Hi <strong>{employee_name}</strong>,</p>
                    <p>Our records show that your scheduled shift <strong>{shift_name}</strong> has started, but no punch-in has been recorded yet.</p>
                    
                    <div class="email-table" style="background: white; padding: 20px; border-radius: 8px; border: 1px solid #dee2e6; margin: 25px 0;">
                        <h3 style="margin-top: 0; color: #8a6d3b; border-bottom: 2px solid #FFD700; padding-bottom: 10px;">Shift Details</h3>
                        <table style="width: 100%; border-collapse: collapse; margin-top: 15px;">
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555; width: 40%;">📅 Date:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333; font-weight: bold;">{date}</td>
                            </tr>
                            <tr class="email-row" style="border-bottom: 1px solid #eee;">
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">⏰ Scheduled Start:</td>
                                <td class="email-value" style="padding: 12px 0; color: #333;">{shift_start_time}</td>
                            </tr>
                            <tr>
                                <td class="email-label" style="padding: 12px 0; font-weight: bold; color: #555;">🕒 Current Time:</td>
                                <td class="email-value" style="padding: 12px 0; color: #d9534f; font-weight: bold;">{current_time}</td>
                            </tr>
                        </table>
                    </div>

                    <div style="text-align: center; margin: 35px 0;">
                        <a href="https://oneinspira.inspiraenterprise.com/home" style="background: linear-gradient(135deg, #f0ad4e, #eea236); color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; font-weight: bold; font-size: 16px; box-shadow: 0 4px 15px rgba(240, 173, 78, 0.3); text-align: center; min-width: 200px;">
                            Punch In Now
                        </a>
                    </div>

                    <div class="email-tip" style="background: #fcf8e3; padding: 15px; border-radius: 5px; margin: 25px 0;">
                        <p style="margin: 0; color: #8a6d3b; font-size: 14px;">
                            <strong>Note:</strong> Timely punch-ins ensure accurate attendance and payroll processing. If you are facing any technical issues with the portal, please inform your manager or HR team immediately.
                        </p>
                    </div>
                </div>
                <div class="email-footer" style="text-align: center; padding: 20px; background: #f8f9fa; border-top: 1px solid #dee2e6;">
                    <p style="color: #666; font-size: 14px; margin: 0;">
                        Best regards,<br>
                        <strong class="oneInspira">one</strong><strong>Inspira HRMS Team</strong><br>
                        <em>This is an automated notification. Please do not reply to this email.</em>
                    </p>
                    <p style="color: #999; font-size: 12px; margin-top: 10px;">
                        © 2025 oneInspira Enterprise Solutions. All rights reserved.
                    </p>
                </div>
            </div>
        </body>
        </html>
            """,
            "text_body": """
PUNCH IN REMINDER - OneInspira

Hi {employee_name},

Our records show that your scheduled shift {shift_name} has started, but no punch-in has been recorded yet.

Scheduled Start: {shift_start_time}
Current Time: {current_time}

To avoid attendance issues, please punch in as soon as possible: 
https://oneinspira.inspiraenterprise.com/home

Best regards,
oneInspira HRMS Team
            """,
        },
    )

    register_notification_templates()
    register_workflow_templates()
