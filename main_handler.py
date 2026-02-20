from dotenv import load_dotenv

load_dotenv() 

import logging
from fastapi import FastAPI, Depends, HTTPException, status, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional
from sqlalchemy.orm import Session
from resources.models import User, MFAEnrollment
from resources.schema import (
    UserCreate, UserLogin, Token,
    MFAEnableRequest, MFAEnableResponse,
    MFAVerifyRequest, MFAVerifyResponse,
    MFALoginVerifyRequest,
    MFAResendRequest, MFAResendResponse
)
from resources.security import hash_password, verify_password
from resources.auth import create_access_token, decode_access_token, create_intermediate_token
from resources.dependencies import get_db
from resources.dependency_auth import get_current_user
from resources.mfa_service import enable_mfa_setup, complete_mfa_setup, verify_login_otp, resend_otp_setup, resend_otp_login
from resources.auth import decode_access_token
from resources.rate_limiter import rate_limiter
from resources.database import engine, Base
from resources.models import User, MFAEnrollment, OTPCode


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create all database tables on startup (if they don't exist)
Base.metadata.create_all(bind=engine)
logger.info("Database tables initialized (users, mfa_enrollments, otp_codes)")

app = FastAPI()

# Register
@app.post("/register", status_code=201)
def register(user: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == user.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        email=user.email,
        hashed_password=hash_password(user.password)
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User created"}

# Login
@app.post("/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    """
    Login endpoint. Returns final access token if MFA is disabled,
    or intermediate token if MFA is enabled.
    """
    db_user = db.query(User).filter(User.email == user.email).first()
    if not db_user or not verify_password(user.password, db_user.hashed_password):
        logger.warning(f"Failed login attempt for email: {user.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )

    # Check if MFA is enabled for this user
    enrollment = db.query(MFAEnrollment).filter(MFAEnrollment.user_id == db_user.id).first()
    mfa_enabled = enrollment and enrollment.enabled

    if mfa_enabled:
        # MFA is enabled - generate OTP and return intermediate token
        try:
            from resources.mfa_service import create_otp_code, send_otp_email
            
            # Create OTP code for login
            otp_code = create_otp_code(db, db_user.id, "login")
            
            # Send OTP email
            send_otp_email(db_user.email, otp_code, "login")
            
            # Create intermediate token
            intermediate_token = create_intermediate_token({"sub": db_user.email})
            
            logger.info(f"MFA login initiated for user {db_user.id} (email: {db_user.email})")
            
            return {
                "intermediate_token": intermediate_token,
                "mfa_required": True,
                "message": "OTP code sent to your email. Please verify to complete login."
            }
        except Exception as e:
            logger.error(f"Failed to send OTP during login for user {db_user.id} (email: {db_user.email}): {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send OTP code. Please try again later."
            )
    else:
        # MFA is not enabled - return final access token (existing behavior)
        token = create_access_token({"sub": db_user.email})
        logger.info(f"Login successful for user {db_user.id} (email: {db_user.email}) - MFA not enabled")
        return Token(access_token=token, token_type="bearer")


# MFA Endpoints

@app.post("/mfa/enable", response_model=MFAEnableResponse, status_code=200)
def enable_mfa(
    request: MFAEnableRequest,
    db: Session = Depends(get_db),
    current_user_email: str = Depends(get_current_user)
):
    """
    Enable MFA for the authenticated user.
    Sends an OTP code to the user's registered email address.
    """
    try:
        # Get user from email
        db_user = db.query(User).filter(User.email == current_user_email).first()
        if not db_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Check rate limiting
        if not rate_limiter.is_allowed(db_user.id):
            reset_time = rate_limiter.get_reset_time(db_user.id)
            logger.warning(f"Rate limit exceeded for user {db_user.id} (email: {current_user_email})")
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Please try again after {reset_time.strftime('%H:%M:%S')}"
            )
        
        # Enable MFA setup
        try:
            otp_sent = enable_mfa_setup(db, db_user.id, db_user.email)
            if otp_sent:
                logger.info(f"MFA setup initiated for user {db_user.id} (email: {current_user_email})")
                return MFAEnableResponse(
                    message="OTP code sent to your email",
                    otp_sent=True
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please try again later."
                )
        except ValueError as e:
            # MFA already enabled
            logger.warning(f"MFA enable attempt for already enabled user {db_user.id} (email: {current_user_email})")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to send OTP email for user {db_user.id} (email: {current_user_email}): {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to send OTP code. Please try again later."
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in enable_mfa: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred"
        )


@app.post("/mfa/verify-setup", response_model=MFAVerifyResponse, status_code=200)
def verify_mfa_setup(
    request: MFAVerifyRequest,
    db: Session = Depends(get_db),
    current_user_email: str = Depends(get_current_user)
):
    """
    Verify OTP code to complete MFA setup.
    """
    try:
        # Get user from email
        db_user = db.query(User).filter(User.email == current_user_email).first()
        if not db_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        # Validate OTP code format
        if not request.otp_code or len(request.otp_code) != 6 or not request.otp_code.isdigit():
            logger.warning(f"Invalid OTP code format from user {db_user.id} (email: {current_user_email})")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid OTP code format"
            )
        
        # Complete MFA setup
        success = complete_mfa_setup(db, db_user.id, request.otp_code)
        
        if success:
            logger.info(f"MFA setup completed successfully for user {db_user.id} (email: {current_user_email})")
            return MFAVerifyResponse(
                message="MFA enabled successfully",
                mfa_enabled=True
            )
        else:
            logger.warning(f"Failed MFA setup verification for user {db_user.id} (email: {current_user_email}) - invalid or expired OTP")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired OTP code. Please request a new code."
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in verify_mfa_setup: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred"
        )


@app.post("/mfa/verify-login", response_model=Token, status_code=200)
def verify_mfa_login(
    request: MFALoginVerifyRequest,
    db: Session = Depends(get_db)
):
    """
    Verify OTP code during login to complete authentication.
    Returns final access token upon successful verification.
    """
    try:
        # Decode intermediate token
        token_payload = decode_access_token(request.intermediate_token)
        if not token_payload:
            logger.warning("Invalid intermediate token provided for MFA login verification")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired intermediate token. Please login again to get a new intermediate token."
            )
        
        # Log token contents for debugging
        logger.info(f"Token payload keys: {list(token_payload.keys())}, mfa_pending: {token_payload.get('mfa_pending')}")
        
        # Validate OTP code format
        if not request.otp_code or len(request.otp_code) != 6 or not request.otp_code.isdigit():
            logger.warning(f"Invalid OTP code format from user {token_payload.get('sub', 'unknown')}")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid OTP code format"
            )
        
        # Verify OTP code
        try:
            user_email = verify_login_otp(db, token_payload, request.otp_code)
            logger.info(f"MFA login verification successful for user (email: {user_email})")
            
            # Create final access token
            final_token = create_access_token({"sub": user_email})
            return Token(access_token=final_token, token_type="bearer")
        
        except ValueError as e:
            # Invalid OTP or token
            logger.warning(f"Failed MFA login verification for user {token_payload.get('sub', 'unknown')}: {e}")
            error_msg = str(e)
            if "OTP" in error_msg:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid or expired OTP code. Please request a new code."
                )
            else:
                # More specific error message
                if "not an MFA pending token" in error_msg:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Invalid token: This is not an intermediate token from login. Please login again to get a new intermediate token (not the access_token)."
                    )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail=f"Invalid intermediate token: {error_msg}"
                    )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in verify_mfa_login: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred"
        )


@app.post("/mfa/resend-otp", response_model=MFAResendResponse, status_code=200)
def resend_otp(
    request: MFAResendRequest,
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials = Security(HTTPBearer(auto_error=False))
):
    """
    Resend OTP code for setup or login.
    For setup: requires authentication.
    For login: requires intermediate token.
    """
    try:
        if request.purpose == "setup":
            # Setup resend - requires authentication
            if not credentials:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )
            
            # Get current user from token
            token_payload = decode_access_token(credentials.credentials)
            if not token_payload:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid authentication token"
                )
            
            current_user_email = token_payload.get("sub")
            if not current_user_email:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid authentication token"
                )
            
            # Get user from email
            db_user = db.query(User).filter(User.email == current_user_email).first()
            if not db_user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )
            
            # Check rate limiting
            if not rate_limiter.is_allowed(db_user.id):
                reset_time = rate_limiter.get_reset_time(db_user.id)
                logger.warning(f"Rate limit exceeded for resend OTP (setup) - user {db_user.id} (email: {current_user_email})")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Please try again after {reset_time.strftime('%H:%M:%S')}"
                )
            
            # Resend OTP for setup
            try:
                otp_sent = resend_otp_setup(db, db_user.id, db_user.email)
                if otp_sent:
                    logger.info(f"OTP resent for setup - user {db_user.id} (email: {current_user_email})")
                    return MFAResendResponse(
                        message="New OTP code sent to your email",
                        otp_sent=True
                    )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Rate limit exceeded. Please try again later."
                    )
            except ValueError as e:
                # MFA already enabled
                logger.warning(f"Resend OTP attempt for already enabled user {db_user.id} (email: {current_user_email})")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(e)
                )
            except Exception as e:
                logger.error(f"Failed to resend OTP email for setup - user {db_user.id} (email: {current_user_email}): {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to send OTP code. Please try again later."
                )
        
        elif request.purpose == "login":
            # Login resend - requires intermediate token
            if not request.intermediate_token:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Intermediate token is required for login OTP resend"
                )
            
            # Decode intermediate token
            token_payload = decode_access_token(request.intermediate_token)
            if not token_payload:
                logger.warning("Invalid intermediate token provided for OTP resend (login)")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid or expired intermediate token"
                )
            
            # Get user from token
            user_email = token_payload.get("sub")
            db_user = db.query(User).filter(User.email == user_email).first()
            if not db_user:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found"
                )
            
            # Check rate limiting
            if not rate_limiter.is_allowed(db_user.id):
                reset_time = rate_limiter.get_reset_time(db_user.id)
                logger.warning(f"Rate limit exceeded for resend OTP (login) - user {db_user.id} (email: {user_email})")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Please try again after {reset_time.strftime('%H:%M:%S')}"
                )
            
            # Resend OTP for login
            try:
                otp_sent = resend_otp_login(db, token_payload)
                if otp_sent:
                    logger.info(f"OTP resent for login - user {db_user.id} (email: {user_email})")
                    return MFAResendResponse(
                        message="New OTP code sent to your email",
                        otp_sent=True
                    )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Rate limit exceeded. Please try again later."
                    )
            except ValueError as e:
                logger.warning(f"Invalid intermediate token for resend OTP (login) - user {db_user.id} (email: {user_email}): {e}")
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid intermediate token"
                )
            except Exception as e:
                logger.error(f"Failed to resend OTP email for login - user {db_user.id} (email: {user_email}): {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to send OTP code. Please try again later."
                )
        
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Purpose must be 'setup' or 'login'"
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in resend_otp: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred"
        )
