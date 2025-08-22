#!/usr/bin/env python3
"""
Debug SMTP connection with detailed logging
"""

import smtplib
import sys
import ssl
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

def test_smtp_detailed():
    """Test SMTP with detailed debugging"""
    
    try:
        from src.core.config import get_settings
        settings = get_settings()
        
        print("SMTP Configuration:")
        print("=" * 50)
        print(f"Host: {settings.smtp_host}")
        print(f"Port: {settings.smtp_port}")
        print(f"User: {settings.smtp_user}")
        print(f"From Email: {settings.emails_from_email}")
        print()
        
        if not settings.smtp_user or not settings.smtp_password:
            print("ERROR: SMTP credentials not configured")
            return False
        
        print("Testing SMTP Connection...")
        print("=" * 50)
        
        # Create SMTP connection with debugging
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port)
        
        # Enable debug output
        server.set_debuglevel(2)  # Maximum debug level
        
        print("\n1. Initial connection established")
        
        # Check if STARTTLS is supported
        print("\n2. Checking STARTTLS support...")
        if server.has_extn('STARTTLS'):
            print("   STARTTLS is supported")
        else:
            print("   WARNING: STARTTLS not supported")
        
        # Start TLS encryption
        print("\n3. Starting TLS encryption...")
        try:
            server.starttls()
            print("   TLS encryption started successfully")
        except Exception as e:
            print(f"   TLS Error: {e}")
            return False
        
        # Check supported authentication methods
        print("\n4. Checking authentication methods...")
        if server.has_extn('AUTH'):
            auth_methods = server.esmtp_features.get('auth', '')
            print(f"   Supported AUTH methods: {auth_methods}")
        
        # Attempt login
        print("\n5. Attempting authentication...")
        try:
            server.login(settings.smtp_user, settings.smtp_password)
            print("   Authentication successful!")
            
            # Test email capabilities
            print("\n6. Testing email capabilities...")
            test_msg = f"""From: {settings.emails_from_email}
To: sudipta.samal@inspiraenterprise.com
Subject: SMTP Test - Connection Successful

This is a test message to verify SMTP connectivity.

Connection Details:
- Host: {settings.smtp_host}
- Port: {settings.smtp_port}
- Encryption: STARTTLS
- User: {settings.smtp_user}

SMTP test completed successfully!
"""
            
            # Send test email
            server.sendmail(
                settings.emails_from_email,
                ["sudipta.samal@inspiraenterprise.com"],
                test_msg
            )
            print("   Test email sent successfully!")
            
        except smtplib.SMTPAuthenticationError as e:
            print(f"   Authentication failed: {e}")
            print("\n   Possible issues:")
            print("   - Incorrect username or password")
            print("   - Account requires app-specific password")
            print("   - Two-factor authentication enabled")
            print("   - Account locked or disabled")
            return False
        except Exception as e:
            print(f"   Login error: {e}")
            return False
        finally:
            server.quit()
        
        return True
        
    except Exception as e:
        print(f"Connection error: {e}")
        return False

def test_outlook_specific():
    """Test Outlook-specific SMTP settings"""
    print("\nOutlook SMTP Requirements:")
    print("=" * 50)
    print("Host: smtp-mail.outlook.com")
    print("Port: 587 (STARTTLS) or 465 (SSL)")
    print("Authentication: Required")
    print("Encryption: STARTTLS or SSL/TLS")
    print()
    print("Common Issues:")
    print("- Modern Authentication may be required")
    print("- App passwords may be needed for some accounts")
    print("- Basic auth might be disabled")
    print()

if __name__ == "__main__":
    print("SMTP Debug Test")
    print("=" * 60)
    
    test_outlook_specific()
    
    success = test_smtp_detailed()
    
    if success:
        print("\nSMTP test successful!")
        print("Check sudipta.samal@inspiraenterprise.com for test email")
    else:
        print("\nSMTP test failed!")
        print("Please check credentials and account settings")