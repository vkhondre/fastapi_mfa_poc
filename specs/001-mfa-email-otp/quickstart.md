# Quickstart Guide: Email OTP Multi-Factor Authentication

**Feature**: Email OTP MFA  
**Date**: 2026-02-09

## Overview

This guide provides a quick walkthrough of the Email OTP MFA feature for developers and testers.

## Prerequisites

- User account registered in the system
- Valid authentication token (for MFA setup)
- Access to the email address registered with the account
- API client (curl, Postman, or similar)

## Feature Flow

### 1. Enable MFA (First Time Setup)

**Step 1: Request MFA Setup**
```bash
POST /mfa/enable
Authorization: Bearer <your_access_token>
```

**Response:**
```json
{
  "message": "OTP code sent to your email address",
  "expires_in": 300
}
```

**Step 2: Check Email**
- Open your registered email inbox
- Find email with subject containing "MFA Setup" or similar
- Note the 6-digit OTP code (e.g., "123456")

**Step 3: Verify OTP Code**
```bash
POST /mfa/verify-setup
Authorization: Bearer <your_access_token>
Content-Type: application/json

{
  "otp_code": "123456"
}
```

**Response:**
```json
{
  "message": "MFA successfully enabled",
  "enabled_at": "2026-02-09T12:00:00Z"
}
```

✅ **MFA is now enabled for your account**

### 2. Login with MFA Enabled

**Step 1: Login with Password**
```bash
POST /login
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "your_password"
}
```

**Response (MFA Enabled):**
```json
{
  "intermediate_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "mfa_required": true,
  "message": "OTP code sent to your email address"
}
```

**Step 2: Check Email for OTP**
- Open your registered email inbox
- Find email with subject containing "Login Verification" or similar
- Note the 6-digit OTP code

**Step 3: Verify OTP to Complete Login**
```bash
POST /mfa/verify-login
Content-Type: application/json

{
  "intermediate_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "otp_code": "123456"
}
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

✅ **Login complete! Use the access_token for authenticated requests**

### 3. Resend OTP Code (If Needed)

If you didn't receive the OTP or it expired, you can request a new one:

**For Setup:**
```bash
POST /mfa/resend-otp
Authorization: Bearer <your_access_token>
Content-Type: application/json

{
  "purpose": "setup"
}
```

**For Login:**
```bash
POST /mfa/resend-otp
Content-Type: application/json

{
  "purpose": "login",
  "intermediate_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Response:**
```json
{
  "message": "New OTP code sent to your email address",
  "expires_in": 300
}
```

⚠️ **Note**: The old OTP code is invalidated when you request a new one.

## Important Notes

### OTP Code Format
- **Format**: 6-digit numeric code (e.g., "123456")
- **Expiration**: 5 minutes from generation
- **Attempts**: Maximum 3 verification attempts per code
- **Rate Limiting**: Maximum 3 OTP requests per 15-minute window

### Error Handling

**Invalid OTP Code:**
```json
{
  "detail": "Invalid or expired OTP code"
}
```

**Rate Limit Exceeded:**
```json
{
  "detail": "Too many requests. Please try again later."
}
```

**MFA Already Enabled:**
```json
{
  "detail": "MFA is already enabled for this account"
}
```

### Security Considerations

- OTP codes are single-use (invalidated after successful verification)
- Failed verification attempts are logged for security monitoring
- Rate limiting prevents abuse and brute-force attacks
- OTP codes are never exposed in API responses
- Email delivery failures are logged but not exposed to users

## Testing Checklist

- [ ] Enable MFA for a test account
- [ ] Verify OTP code during setup
- [ ] Login with MFA enabled (two-step flow)
- [ ] Verify OTP code during login
- [ ] Test resend OTP functionality
- [ ] Test expired OTP code (wait 5+ minutes)
- [ ] Test invalid OTP code (wrong digits)
- [ ] Test rate limiting (4 requests in 15 minutes)
- [ ] Test exceeding 3 verification attempts
- [ ] Verify intermediate token expiration
- [ ] Test login without MFA (MFA disabled account)

## Troubleshooting

**Issue**: OTP code not received
- **Solution**: Check spam folder, verify email address, use resend functionality

**Issue**: "OTP code expired" error
- **Solution**: Request a new OTP code using resend endpoint

**Issue**: "Too many requests" error
- **Solution**: Wait 15 minutes before requesting another OTP code

**Issue**: "Invalid intermediate token" error
- **Solution**: Intermediate tokens expire after 5-10 minutes. Start login flow again.

## API Endpoints Summary

| Endpoint | Method | Purpose | Auth Required |
|----------|--------|---------|---------------|
| `/mfa/enable` | POST | Request MFA setup (send OTP) | Yes (Bearer) |
| `/mfa/verify-setup` | POST | Verify OTP to enable MFA | Yes (Bearer) |
| `/mfa/verify-login` | POST | Verify OTP to complete login | No (uses intermediate token) |
| `/mfa/resend-otp` | POST | Request new OTP code | Conditional |
| `/login` | POST | User login (modified for MFA) | No |

## Next Steps

- Review [data-model.md](./data-model.md) for database schema details
- Review [contracts/mfa-endpoints.yaml](./contracts/mfa-endpoints.yaml) for complete API specification
- Review [spec.md](./spec.md) for full feature requirements
