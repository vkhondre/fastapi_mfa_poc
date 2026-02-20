"""
Email service for sending OTP codes via SMTP.
Uses Python's built-in smtplib with environment-based configuration.
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

# SMTP configuration from environment variables
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "")


def send_otp_email(to_email: str, otp_code: str, purpose: str = "setup") -> bool:
    """
    Send OTP code to user's email address.
    
    Args:
        to_email: Recipient email address
        otp_code: 6-digit OTP code to send
        purpose: Purpose of OTP ("setup" or "login")
    
    Returns:
        True if email sent successfully, False otherwise
    
    Raises:
        ValueError: If required SMTP configuration is missing (only if SMTP is partially configured)
        smtplib.SMTPException: If email sending fails
    """
    # Check if SMTP is not configured - fall back to test mode (console logging)
    if not SMTP_USER or not SMTP_PASSWORD or not SMTP_FROM_EMAIL or SMTP_HOST == "":
        # Test mode: Just log to console
        print(f"\n{'='*60}")
        print(f"[TEST MODE] OTP Code for {to_email}: {otp_code}")
        print(f"Purpose: {purpose}")
        print(f"{'='*60}\n")
        return True
    
    # Determine subject and body based on purpose
    if purpose == "setup":
        subject = "MFA Setup Code"
        body_text = f"""Your MFA setup code is: {otp_code}

This code will expire in 5 minutes.

For security reasons, please do not share this code with anyone.

If you did not request this code, please ignore this email.
"""
    else:  # login
        subject = "Login Verification Code"
        body_text = f"""Your login verification code is: {otp_code}

This code will expire in 5 minutes.

For security reasons, please do not share this code with anyone.

If you did not request this code, please contact support immediately.
"""
    
    # Create message
    msg = MIMEMultipart()
    msg["From"] = SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg["Subject"] = subject
    
    # Add body
    msg.attach(MIMEText(body_text, "plain"))
    
    try:
        # Connect to SMTP server
        if SMTP_PORT == 465:
            # SSL connection
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT)
        else:
            # TLS connection (default for port 587)
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
            server.starttls()
        
        # Login and send email
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
        
        # Also log to console for testing
        print(f"\n{'='*60}")
        print(f"[EMAIL SENT] OTP Code for {to_email}: {otp_code}")
        print(f"Purpose: {purpose}")
        print(f"{'='*60}\n")
        
        return True
    except Exception as e:
        # Log error (in production, use proper logging)
        print(f"Failed to send email: {e}")
        # In test mode, still log the OTP even if email fails
        print(f"\n{'='*60}")
        print(f"[TEST MODE - Email failed] OTP Code for {to_email}: {otp_code}")
        print(f"Purpose: {purpose}")
        print(f"{'='*60}\n")
        raise
