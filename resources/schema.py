from pydantic import BaseModel, EmailStr, Field
from typing import Optional

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# MFA Request/Response Schemas
class MFAEnableRequest(BaseModel):
    """Request schema for enabling MFA (no body needed, user is authenticated)"""
    pass


class MFAEnableResponse(BaseModel):
    """Response schema for MFA enable request"""
    message: str
    otp_sent: bool = True


class MFAVerifyRequest(BaseModel):
    """Request schema for verifying OTP code during setup"""
    otp_code: str = Field(..., min_length=6, max_length=6, description="6-digit OTP code")


class MFAVerifyResponse(BaseModel):
    """Response schema for MFA verification"""
    message: str
    mfa_enabled: bool


class MFALoginVerifyRequest(BaseModel):
    """Request schema for verifying OTP code during login"""
    intermediate_token: str = Field(..., description="Intermediate token from login endpoint")
    otp_code: str = Field(..., min_length=6, max_length=6, description="6-digit OTP code")


class MFAResendRequest(BaseModel):
    """Request schema for resending OTP code"""
    purpose: str = Field(..., description="Purpose: 'setup' or 'login'")
    intermediate_token: Optional[str] = Field(None, description="Required for 'login' purpose")


class MFAResendResponse(BaseModel):
    """Response schema for OTP resend request"""
    message: str
    otp_sent: bool = True
