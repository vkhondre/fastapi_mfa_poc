"""
MFA service for OTP generation, hashing, validation, and MFA enrollment management.
"""
from datetime import datetime, timedelta
import secrets
from sqlalchemy.orm import Session
from resources.models import User, MFAEnrollment, OTPCode
from resources.security import pwd_context
from resources.email_service import send_otp_email
from resources.rate_limiter import rate_limiter

# OTP configuration
OTP_LENGTH = 6
OTP_EXPIRY_MINUTES = 5
MAX_OTP_ATTEMPTS = 3


def generate_otp_code() -> str:
    """
    Generate a cryptographically secure 6-digit numeric OTP code.
    
    Returns:
        6-digit numeric OTP code as string (e.g., "123456")
    """
    # Generate random number between 100000 and 999999
    otp = secrets.randbelow(900000) + 100000
    return str(otp)


def hash_otp_code(otp_code: str) -> str:
    """
    Hash an OTP code using Argon2 (same as password hashing).
    
    Args:
        otp_code: Plain text OTP code
    
    Returns:
        Hashed OTP code
    """
    return pwd_context.hash(otp_code)


def verify_otp_code(otp_code: str, hashed_code: str) -> bool:
    """
    Verify an OTP code against its hash.
    
    Args:
        otp_code: Plain text OTP code to verify
        hashed_code: Hashed OTP code from database
    
    Returns:
        True if OTP code matches, False otherwise
    """
    return pwd_context.verify(otp_code, hashed_code)


def create_otp_code(db: Session, user_id: int, purpose: str) -> str:
    """
    Create a new OTP code for a user, invalidating any existing codes for the same purpose.
    
    Args:
        db: Database session
        user_id: User ID
        purpose: Purpose of OTP ("setup" or "login")
    
    Returns:
        Plain text OTP code (to be sent via email)
    
    Raises:
        ValueError: If purpose is invalid
    """
    if purpose not in ["setup", "login"]:
        raise ValueError("Purpose must be 'setup' or 'login'")
    
    # Invalidate existing OTP codes for this user and purpose
    db.query(OTPCode).filter(
        OTPCode.user_id == user_id,
        OTPCode.purpose == purpose,
        OTPCode.invalidated == False
    ).update({"invalidated": True})
    db.commit()
    
    # Generate new OTP code
    otp_code = generate_otp_code()
    otp_hash = hash_otp_code(otp_code)
    
    # Calculate expiration time
    expires_at = datetime.utcnow() + timedelta(minutes=OTP_EXPIRY_MINUTES)
    
    # Create OTP code record
    otp_record = OTPCode(
        user_id=user_id,
        code_hash=otp_hash,
        purpose=purpose,
        expires_at=expires_at,
        max_attempts=MAX_OTP_ATTEMPTS
    )
    db.add(otp_record)
    db.commit()
    db.refresh(otp_record)
    
    return otp_code


def verify_otp_code_for_user(db: Session, user_id: int, otp_code: str, purpose: str) -> bool:
    """
    Verify an OTP code for a user.
    
    Args:
        db: Database session
        user_id: User ID
        otp_code: Plain text OTP code to verify
        purpose: Purpose of OTP ("setup" or "login")
    
    Returns:
        True if OTP is valid and verified, False otherwise
    """
    # Find valid, unused OTP code for this user and purpose
    otp_record = db.query(OTPCode).filter(
        OTPCode.user_id == user_id,
        OTPCode.purpose == purpose,
        OTPCode.invalidated == False,
        OTPCode.used_at.is_(None),
        OTPCode.expires_at > datetime.utcnow()
    ).first()
    
    if not otp_record:
        return False
    
    # Check if attempts exceeded
    if otp_record.attempts >= otp_record.max_attempts:
        otp_record.invalidated = True
        db.commit()
        return False
    
    # Verify OTP code
    if verify_otp_code(otp_code, otp_record.code_hash):
        # Mark as used
        otp_record.used_at = datetime.utcnow()
        otp_record.invalidated = True
        db.commit()
        return True
    else:
        # Increment attempts
        otp_record.attempts += 1
        if otp_record.attempts >= otp_record.max_attempts:
            otp_record.invalidated = True
        db.commit()
        return False


def enable_mfa_setup(db: Session, user_id: int, user_email: str) -> bool:
    """
    Initiate MFA setup by creating and sending an OTP code.
    
    Args:
        db: Database session
        user_id: User ID
        user_email: User's email address
    
    Returns:
        True if OTP was sent successfully, False if rate limited or already enabled
    
    Raises:
        ValueError: If user already has MFA enabled
    """
    # Check if MFA is already enabled
    enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == user_id).first()
    if enrollment and enrollment.enabled:
        raise ValueError("MFA is already enabled for this user")
    
    # Check rate limiting
    if not rate_limiter.is_allowed(user_id):
        return False
    
    # Create or get enrollment record
    if not enrollment:
        enrollment = MFAEnrollment(user_id=user_id)
        db.add(enrollment)
        db.commit()
        db.refresh(enrollment)
    
    # Create OTP code
    otp_code = create_otp_code(db, user_id, "setup")
    
    # Send email
    try:
        send_otp_email(user_email, otp_code, "setup")
        return True
    except Exception as e:
        # Log error (in production, use proper logging)
        print(f"Failed to send OTP email: {e}")
        raise


def complete_mfa_setup(db: Session, user_id: int, otp_code: str) -> bool:
    """
    Complete MFA setup by verifying the OTP code.
    
    Args:
        db: Database session
        user_id: User ID
        otp_code: OTP code to verify
    
    Returns:
        True if setup completed successfully, False if OTP invalid
    """
    # Verify OTP code
    if not verify_otp_code_for_user(db, user_id, otp_code, "setup"):
        return False
    
    # Get or create enrollment record
    enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == user_id).first()
    if not enrollment:
        enrollment = MFAEnrollment(user_id=user_id)
        db.add(enrollment)
    
    # Enable MFA
    enrollment.enabled = True
    enrollment.enrolled_at = datetime.utcnow()
    db.commit()
    
    return True


def verify_login_otp(db: Session, intermediate_token_payload: dict, otp_code: str) -> str:
    """
    Verify OTP code during login flow and return user email.
    
    Args:
        db: Database session
        intermediate_token_payload: Decoded intermediate token payload (must contain 'sub' with user email)
        otp_code: OTP code to verify
    
    Returns:
        User email if verification successful
    
    Raises:
        ValueError: If intermediate token is invalid or OTP verification fails
    """
    # Extract user email from token
    user_email = intermediate_token_payload.get("sub")
    if not user_email:
        raise ValueError("Invalid intermediate token: missing user email")
    
    # Verify mfa_pending flag
    if not intermediate_token_payload.get("mfa_pending"):
        raise ValueError("Invalid intermediate token: not an MFA pending token")
    
    # Get user
    user = db.query(User).filter(User.email == user_email).first()
    if not user:
        raise ValueError("User not found")
    
    # Verify OTP code
    if not verify_otp_code_for_user(db, user.id, otp_code, "login"):
        raise ValueError("Invalid or expired OTP code")
    
    return user_email


def resend_otp_setup(db: Session, user_id: int, user_email: str) -> bool:
    """
    Resend OTP code for MFA setup.
    
    Args:
        db: Database session
        user_id: User ID
        user_email: User's email address
    
    Returns:
        True if OTP was sent successfully, False if rate limited
    
    Raises:
        ValueError: If MFA is already enabled
    """
    # Check if MFA is already enabled
    enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == user_id).first()
    if enrollment and enrollment.enabled:
        raise ValueError("MFA is already enabled for this user")
    
    # Check rate limiting
    if not rate_limiter.is_allowed(user_id):
        return False
    
    # Create new OTP code (this will invalidate old ones)
    otp_code = create_otp_code(db, user_id, "setup")
    
    # Send email
    try:
        send_otp_email(user_email, otp_code, "setup")
        return True
    except Exception as e:
        # Log error (in production, use proper logging)
        print(f"Failed to send OTP email: {e}")
        raise


def resend_otp_login(db: Session, intermediate_token_payload: dict) -> bool:
    """
    Resend OTP code for login flow.
    
    Args:
        db: Database session
        intermediate_token_payload: Decoded intermediate token payload (must contain 'sub' with user email)
    
    Returns:
        True if OTP was sent successfully, False if rate limited
    
    Raises:
        ValueError: If intermediate token is invalid
    """
    # Extract user email from token
    user_email = intermediate_token_payload.get("sub")
    if not user_email:
        raise ValueError("Invalid intermediate token: missing user email")
    
    # Verify mfa_pending flag
    if not intermediate_token_payload.get("mfa_pending"):
        raise ValueError("Invalid intermediate token: not an MFA pending token")
    
    # Get user
    user = db.query(User).filter(User.email == user_email).first()
    if not user:
        raise ValueError("User not found")
    
    # Check rate limiting
    if not rate_limiter.is_allowed(user.id):
        return False
    
    # Create new OTP code (this will invalidate old ones)
    otp_code = create_otp_code(db, user.id, "login")
    
    # Send email
    try:
        send_otp_email(user_email, otp_code, "login")
        return True
    except Exception as e:
        # Log error (in production, use proper logging)
        print(f"Failed to send OTP email: {e}")
        raise
